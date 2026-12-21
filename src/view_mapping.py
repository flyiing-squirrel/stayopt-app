"""Reusable native-control mapping UI with explicit amount and status semantics."""
import streamlit as st
from src.csv_contracts import ALIASES,auto_mapping,normalize_requests,inventory_from_csv

LABELS={'booking_id':'예약 ID','hotel':'호텔','arrival_date':'도착일','departure_date':'체크아웃일 (숙박 제외)',
    'total_nights':'전체 숙박일수','lead_time':'리드타임 (일)','request_date':'접수일','adr':'객실 금액',
    'is_canceled':'취소 상태','date':'숙박일','capacity':'총 객실 용량','confirmed_rooms':'기존 확정 객실 수'}


def render_mapping(raw,*,key,mode='requests',as_of=None,hotel='Hotel'):
    fields=['date','capacity','confirmed_rooms'] if mode=='inventory' else ['booking_id','hotel','arrival_date',
        'departure_date','total_nights','lead_time','request_date','adr']+(['is_canceled'] if mode=='history' else [])
    auto=auto_mapping(raw.columns);mapping={}
    signature=tuple(str(c) for c in raw.columns)
    if st.session_state.get(f'{key}_columns')!=signature:
        for field in fields+['amount_kind','cancel_values','kept_values']:
            st.session_state.pop(f'{key}_{field}',None)
        st.session_state[f'{key}_columns']=signature
    complete=all(auto.get(f) for f in ['date','capacity','confirmed_rooms']) if mode=='inventory' else bool(auto.get('arrival_date') and auto.get('adr') and (auto.get('total_nights') or auto.get('departure_date')) and (mode=='history' or auto.get('booking_id')))
    with st.expander('컬럼 연결 수정 · 선택 항목 추가',expanded=not complete or mode=='history'):
        st.caption('도착일·체크아웃은 YYYY-MM-DD, 체크아웃 당일은 숙박에 포함하지 않습니다. 날짜에 시각·시간대가 있으면 먼저 정리해 주세요.')
        cols=st.columns(2)
        for i,field in enumerate(fields):
            options=[None]+list(raw.columns)
            mapping[field]=cols[i%2].selectbox(LABELS[field],options,index=options.index(auto.get(field)),
                format_func=lambda x:'연결 안 함' if x is None else str(x),key=f'{key}_{field}')
        kind='nightly';statuses=None
        if mode=='history' and mapping.get('is_canceled'):
            values=sorted(raw[mapping['is_canceled']].dropna().astype(str).str.strip().unique())
            canceled=st.multiselect('취소를 뜻하는 값',values,default=[x for x in values if x in ['1','취소','Canceled','CANCELLED']],key=f'{key}_cancel_values')
            kept=st.multiselect('비취소를 뜻하는 값',values,default=[x for x in values if x in ['0','확정','Check-Out','CONFIRMED']],key=f'{key}_kept_values')
            if set(canceled)&set(kept):st.error('취소·비취소 값이 겹칩니다.');return None
            statuses={**{x:1 for x in canceled},**{x:0 for x in kept}}
    st.caption('연결: '+ ' · '.join(f'{LABELS[f]} ← {mapping[f]}' for f in (['date','capacity','confirmed_rooms'] if mode=='inventory' else ['arrival_date','total_nights','departure_date','adr']) if mapping.get(f)))
    if mode!='inventory':
        kind=st.radio('객실 금액의 의미',['nightly','total'],index=1 if str(mapping.get('adr'))=='총액' else 0,horizontal=True,format_func=lambda x:'객실 1박 단가' if x=='nightly' else '전체 숙박 객실 총액 (박수로 나눔)',key=f'{key}_amount_kind')
        st.caption('금액은 모델과 같은 통화·세금 기준이어야 합니다. 총액은 박수로 나누며 환율·조식 원가 조정은 하지 않습니다.')
    try:
        if mode=='inventory':normalized=inventory_from_csv(raw,mapping,as_of=as_of,hotel=hotel)
        else:normalized=normalize_requests(raw,mapping,history=mode=='history',as_of=as_of,hotel=hotel,amount_kind=kind,status_values=statuses)
    except (ValueError,TypeError,KeyError) as error:
        message=str(error)
        for field,label in LABELS.items():message=message.replace(field,label)
        st.warning(f'입력 확인: {message}');return None
    if mode!='inventory':
        with st.expander('변환 미리보기'):
            st.dataframe(normalized.head(20),hide_index=True,width='stretch')
    return normalized
