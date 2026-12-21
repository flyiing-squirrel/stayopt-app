import numpy as np
import plotly.graph_objects as go
import streamlit as st
from src.optimizer import POLICIES,PROFIT,GAIN,AI_POLICY,YIELD_POLICY
from src.ui import TEAL,BLUE,SLATE,ORANGE,POLICY_LABELS,POLICY_COLORS,chart,decision


def render_overview(bt,frontier_df=None,current_risk=0.05):
    selected=st.selectbox('요약 지표를 볼 전략',POLICIES,index=3,format_func=lambda x:POLICY_LABELS[POLICIES.index(x)],key='overview_policy')
    st.caption('아래 네 지표는 선택한 전략 기준입니다. 금액은 원자료 금액단위이며 마진·이관 비용을 적용한 시나리오 추정치입니다.')
    base,ai=bt.metrics_by_policy[POLICIES[0]],bt.metrics_by_policy[AI_POLICY]
    summary=bt.metrics_by_policy[selected]
    gain=summary['rev']-base['rev']
    gain_pct=gain/base['rev']*100 if base['rev'] else None
    with st.container(key='overview_metrics'):
        cols=st.columns(4)
        cols[0].metric('선택 전략 추정 공헌이익',f"{summary['rev']:,.0f}",help='원자료 금액단위. 입력한 마진과 이관 비용을 적용한 시나리오 값입니다.')
        cols[1].metric('기준 대비 추정 이익차',f'{gain:+,.0f}',f'{gain_pct:+.1f}%' if gain_pct is not None else '기준 이익 0 · 비율 계산 불가')
        cols[2].metric('재생 객실 점유율',f"{100*(1-summary['empty']/(bt.capacity_per_day*bt.n_days)):.1f}%",help='취소 결과를 재생한 호텔 점유 객실박 / 전체 가정 객실박')
        cols[3].metric('재생 고객 이관 (Walk)',f"{summary['walks']:,}건",help=f"전체 숙박 이관 {summary['walk_nights']}객실박 · {summary['walk_days']}개 도착일")
    best=bt.summary_df.loc[bt.summary_df[PROFIT].idxmax()]
    best_label=POLICY_LABELS[POLICIES.index(best['정책'])]
    ai_vs_best=best[PROFIT]-ai['rev']
    body=(f"현재 가정에서 기준 대비 {best[GAIN]:+,.0f}. " +
        (f'AI보다 {ai_vs_best:,.0f} 높습니다. ' if ai_vs_best>1e-6 else 'AI가 최대 추정 이익 전략과 동률이거나 가장 높습니다. ')+
        '과거 결과를 재생한 비교이며 실제 운영 적용 전 추가 검증이 필요합니다.')
    decision(f'이번 시나리오의 최대 추정 이익: {best_label}',body)
    left,right=st.columns([1.7,1],gap='large')
    with left:
        with st.container(border=True):
            st.header('공헌이익의 누적 흐름')
            st.caption('공통 위험 상한을 적용한 다섯 가지 전략 · 원자료 금액단위')
            fig=go.Figure()
            for policy,label,color in zip(POLICIES,POLICY_LABELS,POLICY_COLORS):
                frame=bt.inventory_df[bt.inventory_df.policy==policy]
                fig.add_scatter(x=frame.date,y=frame.scenario_contribution.cumsum(),name=label,
                    line=dict(color=color,width=3 if policy in (AI_POLICY,YIELD_POLICY) else 1.6,
                    dash='dash' if policy==POLICIES[0] else 'solid'),hovertemplate='%{y:,.0f}<extra>%{fullData.name}</extra>')
            fig.update_yaxes(title_text='추정 공헌이익',tickformat=',.0f')
            chart(fig,330)
    with right:
        with st.container(border=True):
            st.header('같은 조건, 다른 전략')
            st.caption('기준 대비 추정 이익차 · 원자료 금액단위')
            fig=go.Figure(go.Bar(x=bt.summary_df[GAIN],y=POLICY_LABELS,orientation='h',
                marker_color=POLICY_COLORS,text=[f'{x:+,.0f}' for x in bt.summary_df[GAIN]],textposition='auto',
                hovertemplate='%{y}<br>추정 이익차 %{x:+,.0f}<extra></extra>'))
            fig.update_yaxes(autorange='reversed')
            chart(fig,330)
    st.header('정책별 결과 요약')
    view=bt.summary_df.copy()
    view['정책']=POLICY_LABELS
    view=view.rename(columns={PROFIT:'추정 공헌이익',GAIN:'기준 대비 이익차','최대 예측 일별 초과확률(%)':'최대 예측 초과확률(%)'})
    st.dataframe(view[['정책','추정 공헌이익','기준 대비 이익차','재생 점유율(%)','재생 Walk 예약(건)','최대 예측 초과확률(%)']].round(2),
        hide_index=True,width='stretch',column_config={'추정 공헌이익':st.column_config.NumberColumn(format='localized'),
        '기준 대비 이익차':st.column_config.NumberColumn(format='localized')})
    st.caption('예측 위험 상한은 동일하지만 실제 재생 Walk 건수는 다를 수 있습니다. 금액은 마진·비용을 적용한 추정치입니다.')
    st.download_button('전략 비교 CSV 다운로드',bt.summary_df.to_csv(index=False).encode('utf-8-sig'),'stayopt_policy_scenarios.csv',icon=':material/download:',on_click='ignore')
    protected=bt.metrics_by_policy[YIELD_POLICY]
    st.subheader('다섯 번째 전략: 고단가 객실 보호')
    p1,p2,p3=st.columns(3)
    p1.metric('기존 AI 대비 추정 이익차',f"{protected['rev']-ai['rev']:+,.0f}")
    p2.metric('가격 보호로 거절한 예약',f"{protected['price_rejections']:,}건")
    p3.metric('접수 객실박 가중 ADR',f"{protected['accepted_weighted_adr']:.1f}")
    st.caption('점유 80% 이상인 숙박일의 기대 기회비용을 합산한 가격 보호 휴리스틱입니다. 수요·가격을 새로 생성하거나 최적 이익을 보장하지 않습니다.')
    with st.expander('검증 데이터에서 고정한 보호 기준'):
        st.json(bt.price_settings)
    with st.expander('전체 성과 지표와 전략 정의'):
        st.write('예약 한도 100%는 모든 숙박일의 접수 건수가 객실 수 이내인 전략입니다. 고정비율 전략도 동일한 위험 상한을 적용합니다. StayOpt AI는 보수적 기대 이익 하한이 양수인 예약을 순차 접수합니다.')
        st.dataframe(bt.summary_df.round(3),hide_index=True,width='stretch')
    st.checkbox('위험–수익 곡선 추가 계산',value=False,key='show_frontier',help='여러 위험 상한을 비교하므로 첫 계산에는 시간이 걸립니다. 현재 운영 설정은 변경하지 않습니다.')
    if frontier_df is not None and not frontier_df.empty:
        with st.container(border=True):
            st.header('위험 상한별 수익–이관(Walk) 트레이드오프')
            st.caption('동일한 검증 가격 기준과 위험 상한에서 기존 AI와 가격 보호 AI를 함께 재생합니다. 유리한 조건을 자동 선택하지 않습니다.')
            fig_f=go.Figure()
            fig_f.add_scatter(x=frontier_df['위험 상한(%)'],y=frontier_df['AI 추정 공헌이익'],
                name='AI 추정 공헌이익',mode='lines+markers',line=dict(color=TEAL,width=3),
                hovertemplate='위험 상한 %{x:.0f}%<br>추정 공헌이익 %{y:,.0f}<extra></extra>')
            fig_f.add_scatter(x=frontier_df['위험 상한(%)'],y=frontier_df['가격 보호 추정 공헌이익'],
                name='가격 보호 AI 공헌이익',mode='lines+markers',line=dict(color=ORANGE,width=3))
            fig_f.add_bar(x=frontier_df['위험 상한(%)'],y=frontier_df['재생 Walk 예약(건)'],
                name='재생 Walk 예약(건)',yaxis='y2',marker_color=ORANGE,opacity=.45,width=1.4,
                hovertemplate='위험 상한 %{x:.0f}%<br>재생 Walk %{y}건<extra></extra>')
            fig_f.add_scatter(x=frontier_df['위험 상한(%)'],y=frontier_df['가격 보호 Walk 예약(건)'],
                name='가격 보호 Walk (건)',yaxis='y2',mode='lines+markers',line=dict(color=ORANGE,dash='dot'))
            fig_f.add_vline(x=current_risk*100,line_dash='dot',line_color=BLUE,
                annotation_text=f'현재 설정 ({current_risk:.0%})',annotation_position='top right')
            fig_f.update_layout(
                xaxis_title='공통 예측 위험 상한 (%)',
                yaxis=dict(title='AI 추정 공헌이익 (원자료 금액단위)',tickformat=',.0f'),
                yaxis2=dict(title='재생 Walk 예약 (건)',overlaying='y',side='right',showgrid=False,rangemode='tozero'),
            )
            chart(fig_f,310)


