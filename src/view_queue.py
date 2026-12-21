"""Observed-cohort risk queue and in-place review. Outcomes are never shown as inputs."""
import pandas as pd
import streamlit as st
from src.data_utils import BOOKING_NUM_COLS,BOOKING_CAT_COLS
from src.result_state import result_key
from src.review import review_selection
from src.view_review import render_review


def render_queue(te,bundle,state,config):
    st.header('우선 확인할 예약')
    frame=te.copy();frame['p_cancel']=bundle.test_probs_cal
    frame=frame.sort_values(['p_cancel','arrival_date','booking_id'],ascending=[False,True,True],kind='stable')
    with st.container(key='review_workspace'):
        listing,detail=st.columns([1.1,1],gap='large')
        with listing, st.container(key='queue_list'):
            st.markdown('<div class="section-index">01 / RESERVATION QUEUE</div>',unsafe_allow_html=True)
            with st.container(key='queue_filters'):
                a,b=st.columns([1.7,1])
                scope=a.selectbox('확인 대상',['높은 취소 위험','전체 예약'],key='review_scope',label_visibility='collapsed')
                query=b.text_input('예약 ID 검색',placeholder='예약 ID 검색',key='review_query',label_visibility='collapsed')
            if scope=='높은 취소 위험':frame=frame[frame.p_cancel>=.6]
            if query:frame=frame[frame.booking_id.astype(str).str.contains(query.strip(),case=False,regex=False)]
            if frame.empty:st.info('조건에 맞는 예약이 없습니다. 검색어를 지우거나 전체 예약으로 바꾸세요.');return
            page_frame=frame
            st.caption(f'과거 예약 {len(frame):,}건 · 행 선택 → 상세 진단·재접수 가정 판정')
            shown=page_frame[['booking_id','p_cancel']].copy()
            shown['p_cancel']=(shown.p_cancel*100).round(1)
            shown=shown.rename(columns={'booking_id':'예약 ID','arrival_date':'도착일','total_nights':'박수','adr':'1박 단가','p_cancel':'취소 확률(%)'})
            key='risk_queue_'+result_key(page_frame.booking_id.tolist(),bundle.model_label)[:12]
            event=st.dataframe(shown,hide_index=True,width='stretch',height=245,on_select='rerun',selection_mode='single-row',key=key)
        with detail, st.container(key='queue_detail'):
            st.markdown('<div class="section-index">02 / BOOKING REVIEW</div>',unsafe_allow_html=True)
            selected=review_selection(page_frame,event.selection.rows)
            request=selected.to_dict()
            row={c:selected[c] for c in BOOKING_NUM_COLS+BOOKING_CAT_COLS}
            render_review(request,float(selected.p_cancel),row,bundle,state,config,key='queue_review',source='과거 예약 재접수 가정')
