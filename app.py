from __future__ import annotations
import hmac
import os
import pandas as pd
from hashlib import sha256
import streamlit as st
from src.data_utils import (
    DEFAULT_DATA_PATH,
    clean_hotel_dataframe,
    default_scenario_capacity,
    load_cleaned_hotel_data,
    temporal_split,
    temporal_split_adaptive,
)
from src.modeling import train_calibrated_cancellation_model
from src.optimizer import compute_risk_frontier, run_newsvendor_overbooking_backtest
import importlib, inspect
import src.ui as _ui_mod
if 'bt' not in inspect.signature(_ui_mod.workspace_summary).parameters:
    _ui_mod = importlib.reload(_ui_mod)
from src.ui import setup_style,chips,workspace_header,workspace_summary
from src.view_overview import render_overview
from src.view_inventory import render_inventory
from src.view_booking import render_booking
from src.view_validation import render_validation
from src.view_channels import render_channels
from src.yield_control import fit_price_protection
from src.channel_analysis import PRESETS
from src.view_batch import render_batch
from src.view_mapping import render_mapping
from src.csv_contracts import read_csv_bytes
from src.admission import AdmissionConfig
from src.view_queue import render_queue
from src.view_inventory_connection import render_inventory_connection


def apply_preset(value):
    st.session_state['risk']=value

def apply_capacity(key,value):
    st.session_state[key]=value

st.set_page_config(page_title='StayOpt | 호텔 운영 의사결정',page_icon='🏨',layout='wide')
setup_style()


def _expected_password() -> str:
    try:
        return str(st.secrets.get('APP_PASSWORD', 'kmis'))
    except Exception:
        return 'kmis'


def require_password() -> None:
    if os.environ.get('STAYOPT_SKIP_AUTH') == '1' or st.session_state.get('_stayopt_authed'):
        return
    st.markdown(
        """<style>
        [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        /* The automatic entrance also runs before the sign-in screen. */
        .block-container { max-width: 520px !important; padding-top: 11vh !important; }
        </style>""",
        unsafe_allow_html=True,
    )
    st.markdown(
        """<div class="lux-auth-card" data-stayopt-ready="login">
          <div class="lux-auth-crest">❖ STAYOPT</div>
          <div class="lux-auth-kicker">PRIVATE CONCIERGE ACCESS</div>
          <h1>StayOpt</h1>
          <p>공유 데모 워크스페이스입니다. 접근 비밀번호를 입력해 주세요. 비공개 고객 데이터는 업로드하지 마세요.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    with st.form('stayopt_auth_form', clear_on_submit=False):
        entered = st.text_input('접근 비밀번호', type='password', placeholder='비밀번호를 입력하세요', key='stayopt_pw_input')
        submitted = st.form_submit_button('워크스페이스 입장', type='primary', width='stretch')
    if submitted:
        if hmac.compare_digest(entered.strip().encode('utf-8'), _expected_password().encode('utf-8')):
            st.session_state['_stayopt_authed'] = True
            st.rerun()
        else:
            st.error('비밀번호가 올바르지 않습니다. 다시 확인해 주세요.')
    st.stop()


require_password()

@st.cache_data(show_spinner=False,max_entries=2,ttl=3600)
def get_hotel_splits(hotel_type,no_deposit_only):
    df=load_cleaned_hotel_data(hotel_type=hotel_type,no_deposit_only=no_deposit_only)
    tr,va,te=temporal_split(df)
    return df,tr,va,te,default_scenario_capacity(va)

@st.cache_resource(show_spinner=False,max_entries=2,ttl=3600)
def get_trained_bundle(hotel_type,no_deposit_only,model_type):
    _,tr,va,te,_=get_hotel_splits(hotel_type,no_deposit_only)
    return train_calibrated_cancellation_model(tr,va,te,model_type,no_deposit_only)

@st.cache_data(show_spinner=False,max_entries=6,ttl=1800)
def get_backtest_result(hotel_type,no_deposit_only,model_type,capacity,margin_rate,walk_mult,max_walk_prob):
    _,_,va,te,_=get_hotel_splits(hotel_type,no_deposit_only)
    bundle=get_trained_bundle(hotel_type,no_deposit_only,model_type)
    return run_newsvendor_overbooking_backtest(te,bundle.test_probs_cal,capacity,margin_rate,walk_mult,max_walk_prob,
        price_protection=fit_price_protection(va))

@st.cache_data(show_spinner=False,max_entries=2,ttl=1800)
def get_risk_frontier(hotel_type,no_deposit_only,model_type,capacity,margin_rate,walk_mult):
    _,_,va,te,_=get_hotel_splits(hotel_type,no_deposit_only)
    bundle=get_trained_bundle(hotel_type,no_deposit_only,model_type)
    return compute_risk_frontier(te,bundle.test_probs_cal,capacity,margin_rate,walk_mult,price_protection=fit_price_protection(va))

@st.cache_data(show_spinner=False,max_entries=1)
def get_sample_template_csv() -> bytes:
    clean=load_cleaned_hotel_data(hotel_type='Resort Hotel')
    return clean.iloc[::max(1,len(clean)//3000)].to_csv(index=False).encode('utf-8-sig')

with st.sidebar:
    st.markdown('<div class="wordmark">StayOpt</div>',unsafe_allow_html=True)
    st.caption('호텔 운영 시나리오 워크스페이스')
    st.divider()
    st.header('분석할 호텔')
    hotel=st.selectbox('대상 호텔',['Resort Hotel','City Hotel'],key='hotel')
    no_deposit=st.toggle('보증금 없는 예약만 분석',key='no_deposit',help='보증금 없음은 무료취소 보장을 의미하지 않습니다. 해당 예약군 전용 가상 재고로 분석합니다.')
    with st.expander('내 호텔 CSV 업로드 (확장)'):
        uploaded_csv=st.file_uploader('자체 예약 CSV 업로드',type=['csv'],key='custom_csv')
        st.download_button('시간 범위를 포함한 정제 샘플 CSV',get_sample_template_csv(),'stayopt_template_sample.csv',mime='text/csv',icon=':material/download:')
    using_custom = uploaded_csv is not None
    try:
        if using_custom:
            raw_up=read_csv_bytes(uploaded_csv.getvalue())
            mapped=render_mapping(raw_up,key='history_map',mode='history',hotel=hotel)
            if mapped is None:st.stop()
            df=clean_hotel_dataframe(mapped,hotel_type='전체 호텔',no_deposit_only=no_deposit)
            tr,va,te=temporal_split_adaptive(df)
            default_cap=default_scenario_capacity(va)
        else:
            df,tr,va,te,default_cap=get_hotel_splits(hotel,no_deposit)
    except (OSError,ValueError,KeyError) as error:
        st.error('호텔 데이터를 불러올 수 없습니다. data/hotel_bookings.csv 또는 업로드 CSV의 컬럼을 확인해 주세요.')
        with st.expander('오류 상세'): st.code(str(error))
        st.stop()
    if min(len(tr),len(va),len(te))==0:
        st.error('현재 예약군에 학습·보정·테스트 데이터가 충분하지 않습니다. 필터를 변경해 주세요.')
        st.stop()
    st.divider()
    with st.expander('운영·비용 가정',expanded=False):
        st.header('운영·비용 가정')
        st.caption('프리셋은 위험 상한만 변경합니다.')
        preset_cols=st.columns(3)
        for col,(name,value) in zip(preset_cols,PRESETS.items()):
            short={2:'안전 2%',5:'균형 5%',10:'수익 10%'}[value]
            col.button(short,key=f'preset_{value}',on_click=apply_preset,args=(value,),
                help=f'{name}: 위험 상한만 {value}%로 변경합니다.')
        capacity_key=f'capacity_{hotel}_{no_deposit}'
        st.caption('가정 용량: 기본 / 공급 제한. 실제 성수기 용량이나 기존 예약을 뜻하지 않습니다.')
        capacity_cols=st.columns(3)
        for col,pct in zip(capacity_cols,[100,75,50]):
            col.button(f'{pct}% 용량',key=f'capacity_preset_{pct}',on_click=apply_capacity,
                args=(capacity_key,max(1,int(default_cap*pct/100))))
        capacity=st.number_input('숙박일별 총 객실 수',min_value=1,max_value=2000,value=default_cap,
            key=f'capacity_{hotel}_{no_deposit}',help='실제 호텔 용량이 아닌 가정입니다. 기본값은 검증 코호트 야간 점유의 70분위수입니다.')
        margin=st.slider('공헌이익률 (%)',0,100,70,5,key='margin',help='매출(ADR)에서 청소·어메니티·수수료 등 변동비를 뺀 비율(고정비 차감 전)입니다. 투숙 공헌이익 = ADR × 숙박일수 × 마진')/100
        walk_mult=st.slider('Walk 이관 비용 배수',0.0,5.0,2.0,.25,key='walk_mult',help='이관 비용 = 해당 예약 ADR × 전체 숙박일수 × 배수')
        risk=st.slider('공통 예측 위험 상한 (%)',0,50,5,key='risk')/100
        st.caption('모든 전략에 같은 일별 잠재 객실 초과확률 상한을 적용합니다. 실제 Walk 발생률을 보장하는 값은 아닙니다.')
        with st.expander('모델 설정'):
            model=st.radio('취소 확률 모델',['Calibrated LightGBM','Calibrated Logistic Regression'],key='model')
            st.caption('과거 학습 → 확률 보정 → 미래 접수 예약 평가. 상세 지표는 검증·리포트에서 확인하세요.')
    show_frontier=st.session_state.get('show_frontier',False)
    model_type='lightgbm' if 'LightGBM' in model else 'logistic'
    st.divider()
    st.caption('데이터: Hotel Booking Demand\n\n관측 예약으로 재생하는 분석용 시나리오')

display_hotel=str(df.hotel.iloc[0]) if using_custom else hotel
workspace_header(display_hotel)

with st.spinner('예약 취소 확률과 연박 객실 재고를 계산하고 있습니다…'):
    try:
        if using_custom:
            # Uploaded data/models stay in this session, not the global app cache.
            custom_key=(sha256(mapped.to_csv(index=False).encode()).hexdigest(),no_deposit,model_type)
            if st.session_state.get('custom_model_key')!=custom_key:
                st.session_state.custom_bundle=train_calibrated_cancellation_model(tr,va,te,model_type,no_deposit)
                st.session_state.custom_model_key=custom_key
            bundle=st.session_state.custom_bundle
            scenario_key=(custom_key,capacity,margin,walk_mult,risk)
            if st.session_state.get('custom_bt_key')!=scenario_key:
                st.session_state.custom_bt=run_newsvendor_overbooking_backtest(te,bundle.test_probs_cal,capacity,margin,walk_mult,risk,
                    price_protection=fit_price_protection(va))
                st.session_state.custom_bt_key=scenario_key
            bt=st.session_state.custom_bt
            frontier_df=compute_risk_frontier(te,bundle.test_probs_cal,capacity,margin,walk_mult,price_protection=fit_price_protection(va)) if show_frontier else None
        else:
            bundle=get_trained_bundle(hotel,no_deposit,model_type)
            bt=get_backtest_result(hotel,no_deposit,model_type,capacity,margin,walk_mult,risk)
            frontier_df=get_risk_frontier(hotel,no_deposit,model_type,capacity,margin,walk_mult) if show_frontier else None
    except (ValueError,RuntimeError) as error:
        st.error('현재 조건으로 분석을 완료하지 못했습니다. 호텔과 운영 가정을 확인해 주세요.')
        with st.expander('오류 상세'): st.code(str(error))
        st.stop()

workspace_summary(te,bundle.test_probs_cal,capacity,risk,bt=bt,margin=margin,walk_mult=walk_mult,model_label=model)

config=AdmissionConfig(margin,walk_mult,risk,fit_price_protection(va))
shared_inventory=render_inventory_connection(bt,display_hotel)
st.markdown('<div class="workspace-journey" aria-hidden="true"><div class="workspace-journey-fill"></div></div>',unsafe_allow_html=True)
t1,t2,t3,t4,t5=st.tabs(['운영 개요','객실 캘린더','예약 진단','일괄 판정','검증·리포트'])
with t1:
    render_queue(te,bundle,shared_inventory,config)
    with st.expander('전략 비교·매출 시나리오 분석', expanded=True):
        render_overview(bt,frontier_df=frontier_df,current_risk=risk)
    with st.expander('채널별 취소 노출 분석'):
        render_channels(te)
with t2:render_inventory(bt,df,tr,va,te)
with t3:render_booking(tr,bundle,bt=bt,state=shared_inventory,config=config)
with t4:render_batch(tr,bundle,config.price_protection,capacity,margin,walk_mult,risk,display_hotel,shared_inventory=shared_inventory)
with t5:render_validation(df,tr,va,te,bundle,bt,hotel if not using_custom else f'업로드 CSV ({uploaded_csv.name})',capacity,margin,walk_mult,risk)


st.markdown('<div class="workspace-footer"><span>StayOpt</span><span>Hotel Booking Demand · 관측 예약 기반 시나리오 분석</span></div>',unsafe_allow_html=True)
