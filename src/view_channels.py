import plotly.graph_objects as go
import streamlit as st
from src.channel_analysis import channel_cancellation_analysis
from src.ui import ORANGE,BLUE,chart
from src.display_labels import category_label


def render_channels(te):
    st.header('채널별 취소 노출 분석')
    st.caption('최종 테스트 예약군의 관측값입니다. 취소 예약의 ADR × 숙박일수는 잠재 예약 금액이며, 수수료·재판매를 반영한 실제 손실이 아닙니다.')
    dimension=st.selectbox('채널 분류',['market_segment','distribution_channel'],
        format_func=lambda x:{'market_segment':'시장 세그먼트','distribution_channel':'유통 경로'}[x],key='channel_dimension')
    data=channel_cancellation_analysis(te,dimension)
    data['channel']=data.channel.map(category_label)
    total=data.canceled_potential_value.sum()
    a,b,c=st.columns(3)
    a.metric('관측 취소율',f'{te.is_canceled.mean():.1%}')
    b.metric('취소 예약 잠재 금액',f'{total:,.0f}',help='원자료 금액단위. 실제 손실 또는 회수 가능한 매출이 아닙니다.')
    c.metric('취소 잠재 금액 최대 채널',str(data.iloc[0].channel) if len(data) else '없음')
    left,right=st.columns(2)
    with left:
        fig=go.Figure(go.Bar(x=data.channel,y=data.canceled_potential_value,marker_color=ORANGE,
            hovertemplate='%{x}<br>취소 잠재 금액 %{y:,.0f}<extra></extra>'))
        fig.update_yaxes(title_text='취소 잠재 금액 (원자료 단위)')
        chart(fig,280)
    with right:
        fig=go.Figure(go.Bar(x=data.channel,y=data.cancel_rate,marker_color=BLUE,
            hovertemplate='%{x}<br>관측 취소율 %{y:.1%}<extra></extra>'))
        fig.update_yaxes(title_text='관측 취소율',tickformat='.0%')
        chart(fig,280)
    labels={'channel':'채널','reservations':'예약 수','cancellations':'취소 수','average_adr':'평균 ADR',
        'average_nights':'평균 박수','potential_booking_value':'전체 잠재 금액','canceled_potential_value':'취소 잠재 금액',
        'cancel_rate':'관측 취소율(%)','canceled_value_ratio':'금액 기준 취소 비중(%)'}
    shown=data.copy()
    shown['cancel_rate']*=100
    shown['canceled_value_ratio']*=100
    st.dataframe(shown.rename(columns=labels).round(2),hide_index=True,width='stretch')
    st.download_button('채널 취소 분석 CSV',shown.rename(columns=labels).to_csv(index=False).encode('utf-8-sig'),
        'stayopt_channel_exposure.csv',icon=':material/download:',on_click='ignore')
