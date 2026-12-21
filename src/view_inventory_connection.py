"""One session-local inventory connection shared by all review screens."""
import pandas as pd
import streamlit as st
from src.view_batch import inventory_controls


def render_inventory_connection(bt,hotel):
    with st.container(key='connection_bar'):
        action,status=st.columns([1,2.4])
    with action.popover('접수 재고 연결',icon=':material/hotel:',key='review_inventory_connection'):
        st.caption('한 번 연결하면 예약 목록·직접 입력·일괄 판정에서 같은 기준 재고를 사용합니다.')
        as_of=st.date_input('재고 스냅샷 기준일',value=pd.Timestamp('2017-05-01').date(),key='review_as_of')
        state=inventory_controls(key='review',start=bt.daily_df.date.min().date(),end=bt.daily_df.date.max().date(),
            capacity=bt.capacity_per_day,hotel=hotel,as_of=as_of,choose_dates=True)
        st.download_button('재고 CSV 양식',pd.DataFrame({'숙박일':['2017-06-01','2017-06-02','2017-06-03'],
            '용량':[bt.capacity_per_day]*3,'확정객실수':[0,0,0]}).to_csv(index=False).encode('utf-8-sig'),
            'stayopt_inventory_template.csv',on_click='ignore',key='shared_inventory_template')
    if state is None:status.caption('접수 재고 미연결 · 취소 리스크 조회는 가능합니다.')
    else:status.caption(f'재고 연결됨 · {state.as_of:%Y-%m-%d} 기준 · {min(state.capacities):%m.%d}–{max(state.capacities):%m.%d} · '+('기존 예약 0실 가정' if 'empty' in state.label else '업로드한 확정 재고'))
    return state
