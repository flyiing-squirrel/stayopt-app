import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from src.optimizer import POLICIES
from src.calendar_ui import month_calendar,move_month
from src.observed_calendar import observed_nightly_calendar
from src.ui import TEAL,BLUE,SLATE,ORANGE,POLICY_LABELS,chart,chips

INVENTORY_LABELS={'date':'숙박일','booked_room_nights':'접수 객실 수','predicted_occupancy':'예측 점유 객실 수',
    'predicted_overflow_prob':'예측 초과확률','replay_potential_occupancy':'재생 투숙 요청 객실 수',
    'replay_occupied':'재생 점유 객실 수','replay_empty':'재생 잔여 객실 수',
    'replay_walk_starts':'재생 이관 예약 수','replay_walk_room_nights':'재생 이관 객실박','scenario_contribution':'추정 공헌이익'}


def render_inventory(bt,df=None,tr=None,va=None,te=None):
    st.header('숙박일 기준 객실 캘린더')
    st.caption('체크인일부터 체크아웃 전날까지 재고를 공유합니다. 월·지표를 선택하고 날짜별 결과를 확인하세요.')
    scope=st.radio('캘린더 데이터 범위',['평가 기간 · 전략 비교','전체 기간 · 관측 기록'],horizontal=True,key='calendar_scope')
    if scope=='전체 기간 · 관측 기록':
        render_observed_inventory(df,tr,va,te)
        return
    if te is not None:
        st.caption(f'평가 예약 도착일 {te.arrival_date.min():%Y.%m.%d}–{te.arrival_date.max():%Y.%m.%d} · 연박을 포함한 마지막 숙박일 {bt.daily_df.date.max():%Y.%m.%d}')
        with st.expander('학습·보정 기간과 전략 차이 안내'):
            st.write(f'학습 예약의 마지막 체크아웃은 {tr.departure_date.max():%Y-%m-%d}, 보정 예약은 {va.departure_date.max():%Y-%m-%d}입니다. 현재 캘린더는 이들과 분리한 평가 예약의 정책 재생입니다.')
            st.write('기본 데이터의 2017년 5~9월은 학습 구간이 아닙니다. 9월은 8월 도착 예약이 이어지는 연박입니다. 재고가 충분한 날짜에는 전략별 객실 수가 같을 수 있습니다. 전체 기간 관측 기록에서 학습·보정 구간도 확인할 수 있습니다.')
    controls=st.columns([1.5,1,1.5])
    with controls[0]:
        policy=st.selectbox('재고를 확인할 전략',POLICIES,index=3,format_func=lambda p:POLICY_LABELS[POLICIES.index(p)],key='inventory_policy')
    inventory=bt.inventory_df[bt.inventory_df.policy==policy].copy()
    inventory['month']=inventory.date.dt.strftime('%Y-%m')
    months=inventory.month.unique().tolist()
    with controls[1]:
        month=st.selectbox('숙박 월',months,key='inventory_month')
    with controls[2]:
        metric=st.selectbox('캘린더 표시 지표',['재생 점유율','재생 잔여 객실','예측 초과확률'],key='calendar_metric')
    frame=inventory[inventory.month==month].copy()
    prev,next_=st.columns(2)
    prev.button('← 이전 달',key='calendar_prev',disabled=month==months[0],on_click=move_month,args=(months,-1))
    next_.button('다음 달 →',key='calendar_next',disabled=month==months[-1],on_click=move_month,args=(months,1))
    grid,detail=st.columns([2.1,1],gap='large')
    with grid:
        selected=month_calendar(frame,metric,bt.capacity_per_day,color_max=max(.01,float(bt.inventory_df.predicted_overflow_prob.max())) if metric=='예측 초과확률' else None)
    with detail:
        with st.container(border=True,key='calendar_detail'):
            row=frame.loc[frame.date==pd.Timestamp(selected)].iloc[0]
            st.markdown(f'<div class="motion-marker" data-motion-identity="{selected}"></div>',unsafe_allow_html=True)
            st.header(pd.Timestamp(selected).strftime('%m월 %d일'))
            st.caption(POLICY_LABELS[POLICIES.index(policy)]+' · 숙박일 결과')
            st.metric('재생 잔여 객실',f'{int(row.replay_empty)}실')
            st.write(f'**재생 점유**　{int(row.replay_occupied)} / {bt.capacity_per_day}실')
            st.write(f'**예측 점유**　{row.predicted_occupancy:.1f}실')
            st.write(f'**예측 초과확률**　{row.predicted_overflow_prob:.2%}')
            st.write(f'**재생 이관 시작**　{int(row.replay_walk_starts)}건')
            st.write(f'**추정 공헌이익**　{row.scenario_contribution:,.0f}')
    st.subheader('선택 날짜 · 다섯 전략 비교')
    comparison=bt.inventory_df[bt.inventory_df.date==pd.Timestamp(selected)].copy()
    comparison['policy']=comparison.policy.map(dict(zip(POLICIES,POLICY_LABELS)))
    comparison['점유율(%)']=(comparison.replay_occupied/bt.capacity_per_day*100).round(1)
    comparison['초과확률(%)']=(comparison.predicted_overflow_prob*100).round(2)
    st.dataframe(comparison[['policy','점유율(%)','replay_empty','초과확률(%)','replay_walk_starts','scenario_contribution']].rename(columns={'policy':'전략','replay_empty':'잔여 객실','replay_walk_starts':'이관 건수','scenario_contribution':'추정 공헌이익'}).round(2),hide_index=True,width='stretch')
    if comparison[['replay_occupied','replay_empty','booked_room_nights']].nunique().max()==1:
        st.info('이 날짜의 접수·점유 객실 수는 다섯 전략에서 같습니다. 여유 재고가 충분하거나 같은 예약만 수용된 경우에는 전략을 바꿔도 차이가 나지 않습니다. 다섯 전략의 계산값을 위 표에 모두 표시했습니다.')
    with st.container(border=True):
        st.header('한 달의 재고 흐름')
        fig=go.Figure()
        fig.add_bar(x=frame.date,y=frame.replay_occupied,name='재생 점유',marker_color=TEAL,opacity=.75)
        fig.add_scatter(x=frame.date,y=frame.predicted_occupancy,name='모델 예측 점유',line=dict(color=BLUE,width=2,dash='dot'))
        fig.add_scatter(x=frame.date,y=frame.booked_room_nights,name='접수된 객실 수',line=dict(color=SLATE,width=1.5))
        fig.add_hline(y=bt.capacity_per_day,line_dash='dash',line_color=ORANGE,annotation_text='가정 객실 수')
        fig.update_yaxes(title_text='객실 수 (실)')
        chart(fig,300)
    with st.expander('선택 월의 날짜별 상세 표'):
        display=frame[list(INVENTORY_LABELS)].rename(columns=INVENTORY_LABELS)
        numeric=display.select_dtypes(include='number').columns
        display[numeric]=display[numeric].round(3)
        st.dataframe(display,hide_index=True,width='stretch')
    st.download_button('전체 숙박일 재고 CSV 다운로드',inventory.drop(columns='month').to_csv(index=False).encode('utf-8-sig'),
        'stayopt_nightly_inventory.csv',icon=':material/download:',on_click='ignore')
    with st.expander('AI 월별 추정 공헌이익 요약'):
        st.dataframe(bt.monthly_df.round(2),hide_index=True,width='stretch')



def render_observed_inventory(df,tr,va,te):
    st.caption('학습·보정 기간을 포함한 원자료 전체의 관측 기록입니다. 모델을 학습한 예약의 결과를 미래 예측 성과로 표시하지 않습니다. 객실 수는 취소 결과를 포함한 예약 기록 집계이며 실제 PMS 재고가 아닙니다.')
    inventory=observed_nightly_calendar(df,tr,va,te)
    months=inventory.date.dt.strftime('%Y-%m').unique().tolist()
    a,b=st.columns(2)
    month=a.selectbox('관측 숙박 월',months,index=len(months)-1,key='observed_month')
    metric=b.selectbox('관측 표시 지표',['관측 투숙 객실 수','관측 예약 객실 수','관측 취소 객실 수'],key='observed_metric')
    field={'관측 투숙 객실 수':'observed_stays','관측 예약 객실 수':'observed_requests','관측 취소 객실 수':'observed_canceled'}[metric]
    frame=inventory[inventory.date.dt.strftime('%Y-%m')==month]
    selected=month_calendar(frame,metric,1,color_max=max(1,inventory[field].max()))
    row=frame.loc[frame.date==pd.Timestamp(selected)].iloc[0]
    st.subheader(f'{selected} · 관측 기록')
    st.dataframe(pd.DataFrame([{'관측 예약 객실 수':int(row.observed_requests),'관측 투숙 객실 수':int(row.observed_stays),'관측 취소 객실 수':int(row.observed_canceled)}]),hide_index=True,width='stretch')
    st.dataframe(pd.DataFrame([{'학습 예약 객실박':int(row.train_rooms),'보정 예약 객실박':int(row.calibration_rooms),'평가 예약 객실박':int(row.test_rooms),'코호트 밖 예약 객실박':int(row.other_rooms)}]),hide_index=True,width='stretch')
    st.caption('같은 숙박일에도 접수일이 다른 예약이 섞일 수 있습니다. 위 코호트 구분은 월 이름이 아니라 예약별 학습·보정·평가 포함 여부를 따릅니다.')
