import pandas as pd
import streamlit as st
from src.admission import InventoryState,AdmissionConfig
from src.csv_contracts import read_csv_bytes
from src.batch import predict_requests,score_requests
from src.view_mapping import render_mapping
from src.result_state import result_key
from src.view_explanation import LABELS
from src.review import review_selection,review_model_row,inventory_before_request
from src.view_review import render_review


def inventory_controls(*,key,start,end,capacity,hotel,as_of,choose_dates=False):
    choice=st.radio('기준 재고 출처',['확정 재고 CSV','명시적 빈 재고 시나리오'],key=f'{key}_source')
    if choice=='확정 재고 CSV':
        st.caption('날짜별 총 객실 수와 기존 확정 객실 수를 받습니다. 기존 확정 객실은 모두 투숙한다고 보수적으로 가정합니다. 이 CSV가 실제 PMS 상태인지 자동 검증하지 않습니다.')
        upload=st.file_uploader('기준 재고 CSV',type=['csv'],key=f'{key}_inventory')
        if upload is None:st.info('재고 CSV가 없으면 접수 판정 대신 판정 불가를 반환합니다.');return None
        try:raw=read_csv_bytes(upload.getvalue())
        except (ValueError,pd.errors.ParserError) as e:st.error(str(e));return None
        return render_mapping(raw,key=f'{key}_inventory_map',mode='inventory',as_of=as_of,hotel=hotel)
    if choose_dates:
        a,b=st.columns(2)
        start=a.date_input('빈 재고 시작 숙박일',value=start,key=f'{key}_start')
        end=b.date_input('빈 재고 마지막 숙박일',value=end,key=f'{key}_end')
    st.caption(f'빈 재고 가정: {pd.Timestamp(start):%Y-%m-%d} ~ {pd.Timestamp(end):%Y-%m-%d} · 매일 {capacity:,}실')
    st.caption('기존 예약이 전혀 없다고 명시하는 가정입니다. 과거 백테스팅 재고를 가져오지 않습니다.')
    if pd.Timestamp(start)>pd.Timestamp(end):st.error('재고 시작일이 마지막 숙박일보다 늦습니다.');return None
    if st.checkbox('위 기간의 기존 예약 0실 가정을 확인합니다',key=f'{key}_empty_ack'):
        return InventoryState.empty(start,end,capacity,hotel=hotel,as_of=as_of,label='explicit user acknowledged empty scenario')
    return None



def render_batch(tr,bundle,protection,capacity,margin,walk_mult,risk,hotel,*,shared_inventory=None):
    st.header('신규 예약 일괄 검토')
    result_area=st.container()
    saved=st.session_state.get('batch_workbench')
    with st.expander('요청 CSV·계산 조건',expanded=saved is None,key=f"batch_editor_{st.session_state.get('batch_editor_revision',0)}"):
        mode=st.radio('처리 방식',['리스크 일괄 조회','순차 접수 계획'],key='batch_mode',horizontal=True)
        st.caption('리스크 조회는 각 요청을 독립 검토합니다. 순차 접수 계획은 앞서 수락한 요청까지 반영합니다. PMS에는 저장하지 않습니다.')
        with st.expander('접수일이 없는 CSV의 기본 날짜'):
            as_of=st.date_input('접수일이 없는 요청에 사용할 날짜',value=pd.Timestamp('2017-05-01').date(),key='batch_as_of')
            st.caption('CSV에 접수일 또는 리드타임이 있으면 각 행의 값을 사용합니다. 검토할 도착일 범위는 결과 위에서 별도로 선택합니다.')
        upload=st.file_uploader('신규 예약 요청 CSV',type=['csv'],key='batch_requests')
        sample=pd.DataFrame({'예약번호':['NEW-1','NEW-2'],'호텔':[hotel]*2,'도착일':['2017-06-01','2017-06-02'],
            '박수':[2,2],'예약일':['2017-05-01']*2,'단가':[120,180]})
        a,b=st.columns(2)
        demo_clicked=a.button('예시 2건 바로 검토',key='batch_demo',disabled=upload is not None)
        if demo_clicked:st.session_state['batch_demo_active']=True
        b.download_button('요청 CSV 양식',sample.to_csv(index=False).encode('utf-8-sig'),'stayopt_requests.csv',on_click='ignore')
        demo=upload is None and st.session_state.get('batch_demo_active',False)
        if upload is None and not demo:
            st.info('CSV를 올리거나 예시로 체험하세요. 예약 ID·도착일·박수·1박 단가가 기본 항목입니다.')
            return
        if demo:
            st.caption('예시 데이터 2건 · 실제 호텔의 신규 예약이 아닙니다.')
            if st.button('예시 닫기',key='batch_demo_close'):
                st.session_state['batch_demo_active']=False;st.session_state.pop('batch_workbench',None);st.rerun()
        try:raw=sample.astype(str) if demo else read_csv_bytes(upload.getvalue())
        except (ValueError,pd.errors.ParserError) as e:st.error(str(e));return
        if len(raw)>5000:st.error('최대 5,000건씩 나누어 업로드하세요.');return
        requests=render_mapping(raw,key='batch_map',as_of=as_of,hotel=hotel)
        if requests is None:return
        state=shared_inventory
        config=AdmissionConfig(margin,walk_mult,risk,protection)
        ready=mode!='순차 접수 계획' or state is not None
        if not ready:st.warning('상단 접수 재고 연결에서 기준 재고를 제공하세요. 요청 CSV는 다시 올리지 않습니다.')
        run=st.button('일괄 계산 실행',type='primary',key='batch_run',disabled=not ready)
    context=result_key(requests,state,mode,as_of,config,id(bundle))
    if ready and (run or demo_clicked):
        try:
            probabilities,imputed=predict_requests(requests,tr,bundle)
            result,final_state=score_requests(requests,probabilities,state,config,sequential=mode=='순차 접수 계획')
        except (ValueError,KeyError,TypeError) as e:st.error(f'입력을 확인하세요: {e}');return
        saved=(context,result,imputed,probabilities)
        st.session_state['batch_workbench']=saved
        st.session_state['batch_editor_revision']=st.session_state.get('batch_editor_revision',0)+1
        st.rerun()
    if saved is None:return
    with result_area:
        if saved[0]!=context:
            st.info('요청·모델·재고 또는 운영 조건이 바뀌었습니다. 아래 계산 조건에서 일괄 계산 실행을 눌러 갱신하세요.')
            return
        _,result,imputed,probabilities=saved
        signature=result_key(requests.booking_id.tolist(),requests.arrival_date.tolist())[:10]
        period=st.date_input('검토할 도착일 범위',value=(requests.arrival_date.min().date(),requests.arrival_date.max().date()),key=f'batch_arrival_range_{signature}')
        if len(period)!=2:st.info('시작일과 종료일을 모두 선택해 주세요.');return
        visible_result=result[result.arrival_date.between(pd.Timestamp(period[0]),pd.Timestamp(period[1]))]
        st.caption('여러 날짜의 요청을 한 번에 검토합니다. 표시 범위를 줄여도 앞서 접수된 예약의 재고 반영은 유지합니다.')
        if visible_result.empty:st.info('선택한 도착일 범위에 요청이 없습니다.');return
        st.caption(f"선택 기간 {len(visible_result):,}건 / 전체 {len(result):,}건 · 취소 위험 60% 이상 {int(visible_result.p_cancel.ge(.6).sum()):,}건 · "+
            (f"수락 {int(visible_result.status.eq('accepted').sum()):,}건 / 거절 {int(visible_result.status.eq('rejected').sum()):,}건 / 판정 불가 {int(visible_result.status.eq('unavailable').sum()):,}건" if mode=='순차 접수 계획' else '각 요청을 독립 검토'))
        with st.container(key='batch_workspace'):
            listing,detail=st.columns([1.1,1],gap='large')
            with listing:
                shown=visible_result[['booking_id','p_cancel','status']].copy()
                shown['p_cancel']=(shown.p_cancel*100).round(1)
                shown['status']=shown.status.map({'accepted':'수락','rejected':'거절','unavailable':'판정 불가','scored_only':'리스크 조회'})
                shown=shown.rename(columns={'booking_id':'예약 ID','arrival_date':'도착일','adr':'1박 단가','p_cancel':'취소 확률(%)','status':'판정'})
                if mode=='리스크 일괄 조회':shown=shown.drop(columns='판정')
                st.caption('행을 누르면 조건을 다시 입력하지 않고 상세 진단과 접수 판정을 확인합니다.')
                event=st.dataframe(shown,hide_index=True,width='stretch',height=min(245,36*(len(shown)+1)+4),on_select='rerun',selection_mode='single-row',key='batch_review_table_'+result_key(context,period)[:12])
            with detail:
                chosen=review_selection(visible_result,event.selection.rows)
                request=requests.loc[requests.booking_id==chosen.booking_id].iloc[0].to_dict()
                row,missing=review_model_row(request,tr,bundle)
                review_state=inventory_before_request(requests,probabilities,state,config,chosen.booking_id) if mode=='순차 접수 계획' else state
                render_review(request,float(chosen.p_cancel),row,bundle,review_state,config,key='batch_review',
                    source=('예시 요청 · ' if demo else '업로드 요청 · ')+('접수 순서상 직전 재고' if mode=='순차 접수 계획' else '신규 요청 독립 검토'),imputed=missing)
        with st.expander('결과 다운로드·판정 감사'):
            st.download_button('선택 기간 예측·판정 CSV',visible_result.to_csv(index=False).encode('utf-8-sig'),'stayopt_batch_decisions.csv',key='batch_download',on_click='ignore')
            st.download_button('전체 요청 감사 CSV',result.to_csv(index=False).encode('utf-8-sig'),'stayopt_batch_all_audit.csv',key='batch_all_download',on_click='ignore')
            st.dataframe(visible_result,hide_index=True,width='stretch')
