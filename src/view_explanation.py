import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from src.ui import TEAL,ORANGE,SLATE,chart
from src.explanations import explain_single_booking
from src.display_labels import category_label

LABELS={'lead_time':'리드타임','arrival_month_num':'도착 월','stays_in_weekend_nights':'주말 박수',
'stays_in_week_nights':'주중 박수','adults':'성인','children':'아동','babies':'유아','is_repeated_guest':'재방문 여부',
'previous_cancellations':'과거 취소','previous_bookings_not_canceled':'과거 정상 예약','adr':'1박 단가',
'required_car_parking_spaces':'주차 요청','total_of_special_requests':'특별 요청','meal':'식사 조건',
'market_segment':'시장 세그먼트','distribution_channel':'유통 경로','reserved_room_type':'예약 객실 유형',
'deposit_type':'보증금 유형','customer_type':'고객 유형'}


def readable_input(feature,value):
    units={'lead_time':'일','arrival_month_num':'월','stays_in_week_nights':'박','stays_in_weekend_nights':'박','previous_cancellations':'회','previous_bookings_not_canceled':'회','total_of_special_requests':'건','required_car_parking_spaces':'대','adults':'명','children':'명','babies':'명'}
    if feature in units:
        try:return f'{float(value):g}{units[feature]}'
        except (ValueError,TypeError):return str(value)
    if feature=='adr':return f'{float(value):,.2f} (1박)'
    if feature=='is_repeated_guest':return '재방문' if float(value) else '첫 방문'
    return category_label(str(value))


def render_explanation(bundle,row,download_key='explanation_download'):
    explanation=explain_single_booking(bundle,row)
    frame=explanation.contributions.copy()
    st.subheader('운영자가 확인할 조건')
    st.write('모델이 이 예약을 어떤 방향으로 판단했는지, 영향이 큰 조건부터 정리했습니다.')
    up=frame[frame.contribution>1e-8].sort_values('contribution',ascending=False).head(3)
    down=frame[frame.contribution< -1e-8].sort_values('contribution').head(3)
    a,b=st.columns(2)
    with a:
        st.markdown('<p style="color:#B42318;font-weight:700">↑ 취소 위험을 높게 본 조건</p>',unsafe_allow_html=True)
        for item in up.itertuples():st.write(f'• **{LABELS.get(item.feature,item.feature)}: {readable_input(item.feature,row[item.feature])}**')
        if up.empty:st.write('뚜렷하게 높이는 조건이 없습니다.')
    with b:
        st.markdown('<p style="color:#1D4ED8;font-weight:700">↓ 취소 위험을 낮게 본 조건</p>',unsafe_allow_html=True)
        for item in down.itertuples():st.write(f'• **{LABELS.get(item.feature,item.feature)}: {readable_input(item.feature,row[item.feature])}**')
        if down.empty:st.write('뚜렷하게 낮추는 조건이 없습니다.')
    st.caption('예약 조건을 재확인하거나 고객에게 사전 연락할 때 참고하세요. 이 조건을 바꾸면 취소율이 얼마나 달라지는지를 뜻하지는 않습니다.')
    with st.expander('전문가용 · 변수별 기여도와 계산 상세'):
        st.caption(f'{explanation.method} · 보정 전 위험 점수(로그오즈). 빨강은 점수 상승(+), 파랑은 하락(−)입니다. 확률 변화(%p) 또는 인과적 원인이 아닙니다.')
        top=frame.head(7);other=float(frame.iloc[7:].contribution.sum())
        labels=[LABELS.get(f,f) for f in top.feature]+['나머지 입력 합계'];values=top.contribution.tolist()+[other]
        fig=go.Figure(go.Waterfall(orientation='h',measure=['absolute']+['relative']*len(values)+['total'],y=['기준 점수']+labels+['최종 위험 점수'],x=[explanation.baseline_raw]+values+[0],
            increasing=dict(marker_color='#B42318'),decreasing=dict(marker_color='#1D4ED8'),totals=dict(marker_color=SLATE),connector=dict(line=dict(color='#B8C4CE')),hovertemplate='%{y}<br>기여 %{x:+.3f}<extra></extra>'))
        fig.update_yaxes(autorange='reversed');fig.update_xaxes(title_text='위험 점수 (로그오즈)')
        chart(fig,330,key=f'{download_key}_chart')
        st.caption(f'기준 {explanation.baseline_raw:+.3f} + 기여 합계 {frame.contribution.sum():+.3f} = 최종 점수 {explanation.raw_score:+.3f} · 보정 전 {explanation.raw_probability:.1%} → 보정 후 {explanation.calibrated_probability:.1%}')
        frame['feature']=frame.feature.map(lambda x:LABELS.get(x,x))
        st.dataframe(frame.rename(columns={'feature':'입력','contribution':'로그오즈 기여','input':'입력값'}),hide_index=True,width='stretch')
        st.download_button('개별 기여도 CSV',frame.to_csv(index=False).encode('utf-8-sig'),'stayopt_booking_explanation.csv',on_click='ignore',key=download_key)
    return explanation
