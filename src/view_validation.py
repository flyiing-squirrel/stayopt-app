import numpy as np
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path
import pandas as pd
from src.optimizer import METHODOLOGY
from src.report_export import build_stayopt_html_report
from src.ui import TEAL,BLUE,SLATE,chart,chips
from src.view_explanation import LABELS


def render_validation(df,tr,va,te,bundle,bt,hotel,capacity,margin,walk_mult,risk):
    st.header('모델 검증과 분석 내보내기')
    st.caption('모델의 구분 성능과 확률 신뢰도를 확인하고, 가정을 포함한 결과를 내려받으세요.')
    st.header('보고서·고위험 예약 다운로드')
    threshold=st.slider('고위험 예약 조회 기준 (%)',10,100,60,5,key='high_risk_threshold',help='내보낼 예약을 추리는 기준입니다. 모델이나 접수 위험 상한은 변경하지 않습니다.')/100
    export=te[['booking_id','booking_date','arrival_date','departure_date','adr']].copy()
    export['predicted_cancel_probability']=bundle.test_probs_cal
    high=export[export.predicted_cancel_probability>=threshold].sort_values('predicted_cancel_probability',ascending=False)
    a,b,c=st.columns(3)
    with a:
        st.download_button(f'고위험 예약 {len(high):,}건 CSV',high.to_csv(index=False).encode('utf-8-sig'),'stayopt_high_risk.csv',icon=':material/download:',width='stretch',on_click='ignore')
    with b:
        report=build_stayopt_html_report(hotel,bundle.model_label,{'가정 객실 수':str(capacity),'공헌이익률':str(margin),'Walk 비용 배수':str(walk_mult),'공통 예측 위험 상한':f'{risk:.0%}',
            '가격 보호 검증 기준':str(bt.price_settings),'테스트 접수 시작':str(te.booking_date.min().date())},bt.summary_df,bt.monthly_df,'관측 결과를 재생한 시나리오 추정치이며 실현 매출 개선의 증거가 아닙니다.')
        st.download_button('검증·가정 포함 HTML',report.encode('utf-8'),'stayopt_scenario_report.html',mime='text/html',icon=':material/description:',width='stretch',on_click='ignore')
    with c:
        st.download_button('예약별 정책 결정 감사 CSV',bt.decisions_df.to_csv(index=False).encode('utf-8-sig'),'stayopt_decisions.csv',icon=':material/download:',width='stretch',on_click='ignore')
    if high.empty:
        st.info('현재 모델과 예약군에서 선택 기준 이상인 예약이 없습니다. 빈 CSV에도 컬럼 구조는 유지됩니다.')
    else:
        preview=high.head(30).copy()
        for col in ['booking_date','arrival_date','departure_date']:preview[col]=preview[col].dt.strftime('%Y-%m-%d')
        preview['predicted_cancel_probability']=(preview.predicted_cancel_probability*100).round(1)
        with st.expander('고위험 예약 미리보기 (상위 30건)',expanded=True):
            st.dataframe(preview.rename(columns={'booking_id':'예약 ID','booking_date':'접수일','arrival_date':'도착일','departure_date':'체크아웃일','adr':'1박 단가','predicted_cancel_probability':'추정 취소율(%)'}),hide_index=True,width='stretch')
    st.divider()
    experiment=Path(__file__).resolve().parents[1]/'docs'/'feature_comparison.csv'
    if experiment.exists():
        with st.expander('별도 피처 실험: 정보 시점 감사와 전후 비교'):
            st.warning('도착 하루 전 스냅샷을 반복 사용한 회고적 벤치마크입니다. 최초 접수 시점 가용성을 보증하지 않으며 실험 모델을 운영 모델로 교체하지 않았습니다.')
            st.dataframe(pd.read_csv(experiment),hide_index=True,width='stretch')
            st.download_button('피처 실험 CSV',experiment.read_bytes(),'stayopt_feature_comparison.csv')
    a,b,c=st.columns(3)
    a.metric('테스트 ROC-AUC',f'{bundle.auc_cal:.4f}',help='취소와 비취소 예약의 순위를 구분하는 능력. 1에 가까울수록 높습니다.')
    b.metric('테스트 Brier Score',f'{bundle.brier_cal:.4f}',help=f'확률 오차. 낮을수록 좋습니다. 보정 전 {bundle.brier_raw:.4f}.')
    c.metric('예측 / 관측 취소율',f'{bundle.test_probs_cal.mean():.1%} / {te.is_canceled.mean():.1%}')
    gap=(bundle.test_probs_cal.mean()-te.is_canceled.mean())*100
    st.caption(f'평균 예측은 관측 취소율보다 {abs(gap):.1f}%p '+('높습니다.' if gap>=0 else '낮습니다.')+' ROC-AUC는 정확도(정답률)가 아니며, Brier는 낮을수록 확률 오차가 작습니다.')
    left,right=st.columns(2,gap='large')
    with left:
        with st.container(border=True):
            st.header('예측 확률은 실제 비율과 맞는가?')
            fig=go.Figure()
            for label,frame,color in [('보정 전',bundle.calib_raw_df,SLATE),('보정 후',bundle.calib_cal_df,TEAL)]:
                fig.add_scatter(x=frame['예측 확률'],y=frame['실제 취소율'],name=label,line_color=color,mode='lines+markers')
            fig.add_scatter(x=[0,1],y=[0,1],name='예측·관측 일치선',line=dict(color=SLATE,dash='dash'),mode='lines')
            fig.update_xaxes(title_text='예측 취소 확률',tickformat='.0%')
            fig.update_yaxes(title_text='관측 취소율',tickformat='.0%')
            chart(fig,320)
    with right:
        with st.container(border=True):
            st.header('모델 전체의 주요 입력')
            frame=bundle.feature_importance_df.head(8).iloc[::-1].copy()
            frame['변수']=frame['변수'].map(lambda x:LABELS.get(x,x))
            fig=go.Figure(go.Bar(x=frame['중요도(%)'],y=frame['변수'],orientation='h',marker_color=TEAL))
            fig.update_xaxes(title_text='모델 중요도 (%)')
            chart(fig,320)
    st.caption('중요도는 모델 전체의 입력 기여 지표이며 개인별 원인이나 정책의 인과효과가 아닙니다. 상수 확률 기준 Brier: '+f'{np.mean((te.is_canceled-va.is_canceled.mean())**2):.4f}')
    with st.expander('시간 분리·결과 확정 기준'):
        st.dataframe([{'구분':'학습','예약 수':len(tr),'기준':f'예정 체크아웃 최종 {tr.departure_date.max():%Y-%m-%d}'},
            {'구분':'확률 보정','예약 수':len(va),'기준':f'접수 시작 {va.booking_date.min():%Y-%m-%d} · 체크아웃 최종 {va.departure_date.max():%Y-%m-%d}'},
            {'구분':'최종 테스트','예약 수':len(te),'기준':f'접수 시작 {te.booking_date.min():%Y-%m-%d} · 도착 최종 {te.arrival_date.max():%Y-%m-%d}'}],hide_index=True,width='stretch')
        st.caption('예정 체크아웃을 결과 확정 시점의 보수적 대리값으로 사용합니다. 입력의 최초 예약 시점 스냅샷 부재는 별도 한계입니다.')
    with st.expander('관측 데이터: 예약 경로·보증금별 취소 패턴'):
        eda=df.groupby(['market_segment','deposit_type']).is_canceled.agg(['count','mean']).reset_index()
        eda['mean']*=100
        st.dataframe(eda.rename(columns={'market_segment':'시장 세그먼트','deposit_type':'보증금 유형','count':'관측 예약 수','mean':'관측 취소율(%)'}).round(1),hide_index=True,width='stretch')
    with st.expander('관측값·모델 추정·운영 가정의 전체 정의'):
        st.subheader('숫자를 읽는 세 가지 기준')
        st.markdown("""
**관측값 — 원자료에 기록된 사실**

예약, 취소 여부, 1박 단가(ADR), 숙박일수입니다. 취소 예약의 금액 전체를 실제 손실로 해석하지 않습니다.

**모델 추정 — 계산으로 얻은 값**

취소 확률, 정책별 점유·이관·공헌이익입니다. 미래의 실현 매출이나 정책의 인과적 개선액을 뜻하지 않습니다.

**운영 가정 — 사용자가 정한 조건**

객실 수, 마진, 이관 비용, 허용 위험입니다. 실제 호텔의 객실 유형·수수료·고정비·재판매·평판 비용을 모두 반영하지는 않습니다.
""")
        st.subheader('상세 계산 규칙')
        st.markdown('\n\n'.join(f'- {line.strip()}' for line in METHODOLOGY.splitlines() if line.strip()))
    st.divider()
    st.header('비즈니스 모델 및 도입 가치 (B2B SaaS)')
    b1, b2, b3 = st.columns(3, gap='medium')
    with b1:
        with st.container(border=True):
            st.markdown('**1. 타깃 고객 (Target)**')
            st.write('자체 RMS(수익관리 시스템) 도입 비용이 부담되는 중소·부티크 호텔, 리조트, 대형 펜션 및 PMS 연동 파트너')
    with b2:
        with st.container(border=True):
            st.markdown('**2. 핵심 가치 (Value)**')
            st.write('예약 취소로 버려지는 빈 객실 손실을 줄이되, Walk(초과예약) 위험을 허용 상한 내에서 통제하는 데이터 기반 의사결정 지원')
    with b3:
        with st.container(border=True):
            st.markdown('**3. 수익 모델 (Revenue)**')
            st.write('객실 규모별 월간 SaaS 구독(예: 50실 이하 월 29만 원~) + 기존 PMS 연동 API 및 맞춤형 리포트 엔터프라이즈 플랜')

