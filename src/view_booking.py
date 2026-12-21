"""Manual entry is secondary to the queue; submitted results stay above the editor."""
import pandas as pd
import streamlit as st
from src.data_utils import BOOKING_NUM_COLS,BOOKING_CAT_COLS
from src.modeling import predict_single_booking
from src.batch import model_request_frame
from src.result_state import result_key
from src.display_labels import category_label
from src.view_review import render_review


def render_booking(tr,bundle,bt=None,margin=.7,walk_mult=2.,risk=.05,*,state=None,config=None):
    st.header('예약 직접 입력')
    st.caption('목록에 없는 새 요청을 진단합니다. 목록의 예약은 운영 개요나 일괄 판정에서 행을 눌러 바로 검토하세요.')
    result_area=st.container()
    saved=st.session_state.get('manual_review')
    context=result_key(id(bundle),str(tr.hotel.iloc[0]))
    if saved is not None and saved[0]!=context:
        st.session_state.pop('manual_review',None);saved=None
    default_arrival=bt.daily_df.date.iloc[len(bt.daily_df)//2].date() if bt is not None else pd.Timestamp('2017-06-01').date()
    with st.expander('예약 조건 입력·수정',expanded=saved is None,key=f"manual_editor_{st.session_state.get('manual_editor_revision',0)}"):
        with st.form('booking_diagnosis'):
            a,b=st.columns(2)
            request_date=a.date_input('예약 접수일',value=pd.Timestamp('2017-05-01').date(),key='single_as_of')
            arrival=b.date_input('도착일',value=default_arrival,key='booking_arrival_date')
            total_nights=a.number_input('전체 숙박일수 (박)',0,365,3,key='booking_nights')
            adr=b.number_input('객실 1박 단가',min_value=.01,value=120.,key='booking_adr',help='학습 데이터와 같은 통화·세금 기준입니다.')
            with st.expander('고객 이력·예약 경로 (선택)'):
                st.caption('수정하지 않은 항목은 학습 코호트의 대표값입니다. 주중·주말 박수와 리드타임은 자동 계산합니다.')
                a,b=st.columns(2)
                prev=a.number_input('과거 취소 횟수',0,100,0,key='booking_previous')
                special=b.number_input('특별 요청 건수',0,10,0,key='booking_special')
                segment=a.selectbox('시장 세그먼트',sorted(tr.market_segment.unique()),index=sorted(tr.market_segment.unique()).index(tr.market_segment.mode().iloc[0]),key='booking_segment',format_func=category_label)
                channel=b.selectbox('유통 경로',sorted(tr.distribution_channel.unique()),index=sorted(tr.distribution_channel.unique()).index(tr.distribution_channel.mode().iloc[0]),key='booking_channel',format_func=category_label)
                deposit=a.selectbox('보증금 유형',sorted(tr.deposit_type.unique()),index=sorted(tr.deposit_type.unique()).index(tr.deposit_type.mode().iloc[0]),key='booking_deposit',format_func=category_label)
                parking=b.number_input('주차 공간 요청 (대)',0,10,0,key='booking_parking')
            submitted=st.form_submit_button('예약 진단하기',type='primary')
    if submitted:
        lead=(pd.Timestamp(arrival)-pd.Timestamp(request_date)).days
        if lead<0 or total_nights==0:
            st.session_state.pop('manual_review',None)
            with result_area:st.error('숙박일수를 1박 이상 입력하고, 도착일이 접수일 이후인지 확인해 주세요.')
            return
        row={c:float(tr[c].median()) for c in BOOKING_NUM_COLS}
        row.update({c:tr[c].mode().iloc[0] for c in BOOKING_CAT_COLS})
        row.update(lead_time=lead,adr=adr,previous_cancellations=prev,total_of_special_requests=special,
            required_car_parking_spaces=parking,market_segment=segment,distribution_channel=channel,deposit_type=deposit)
        request={**row,'booking_id':'MANUAL-PREVIEW','arrival_date':pd.Timestamp(arrival),
            'booking_date':pd.Timestamp(request_date),'total_nights':total_nights,'hotel':str(tr.hotel.iloc[0])}
        normalized,_=model_request_frame(pd.DataFrame([request]),tr,bundle)
        row={c:normalized.iloc[0][c] for c in BOOKING_NUM_COLS+BOOKING_CAT_COLS}
        p=predict_single_booking(bundle,row)
        saved=(context,request,row,p)
        st.session_state['manual_review']=saved
        st.session_state['manual_editor_revision']=st.session_state.get('manual_editor_revision',0)+1
        st.rerun()
    if saved is None:
        with result_area:st.info('접수일·도착일·박수·단가를 확인한 뒤 진단하세요. 재고 연결 시 접수 판정까지 함께 표시됩니다.')
        return
    with result_area:
        st.caption('마지막 제출 조건입니다. 아래 입력을 바꿨다면 예약 진단하기를 눌러 갱신하세요.')
        render_review(saved[1],saved[3],saved[2],bundle,state,config,key='manual_review',source='신규 요청 미리보기')
