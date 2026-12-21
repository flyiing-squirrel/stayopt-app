"""Same result-first review panel used by the queue, manual entry and batch."""
from html import escape
import pandas as pd
import streamlit as st
from src.admission import assess_booking
from src.view_explanation import render_explanation,LABELS

REASONS={'accepted':'수락 가능','risk':'객실 초과 위험이 상한을 넘습니다',
'price_protection':'더 높은 단가가 필요합니다','nonpositive_expected_margin':'기대 이익이 부족합니다',
'unknown_inventory_horizon':'숙박일 전체의 재고가 필요합니다','before_inventory_snapshot':'예약 접수일 이후의 재고입니다',
'price_reference_not_available':'해당 접수일에 사용할 가격 기준이 없습니다',
'duplicate_booking_id':'이미 반영된 예약입니다','hotel_mismatch':'재고와 예약의 호텔이 다릅니다'}


def render_review(request,p,row,bundle,state,config,*,key,source,imputed=()):
    booking_id=str(request['booking_id']);arrival=pd.Timestamp(request['arrival_date']);nights=int(request['total_nights'])
    st.markdown(f'<div class="motion-marker" data-motion-identity="{escape(booking_id,quote=True)}"></div>',unsafe_allow_html=True)
    st.subheader(f'예약 {booking_id}')
    st.caption(f"{source} · {arrival:%Y-%m-%d} 도착 · {nights}박 · 1박 {float(request['adr']):,.2f}")
    verdict=None
    if state is not None:
        verdict=assess_booking(state,booking_id,arrival,nights,float(request['adr']),float(p),int(request['lead_time']),
            config,hotel=str(request['hotel']))
    with st.container(key=f'{key}_result'):
        a,b=st.columns(2)
        a.metric('추정 취소 확률',f'{p:.1%}')
        b.metric('접수 판정',('수락 가능' if verdict['accepted'] else ('판정 불가' if verdict['status']=='unavailable' else '거절')) if verdict else '미판정')
    gauge_pct = max(0.0,min(1.0,float(p))) * 100
    gauge_color = '#A16D34' if p >= .6 else '#285846'
    gauge_label = '우선 확인 대상' if p >= .6 else '취소 위험 참고'
    st.markdown(f'<div class="risk-gauge" role="img" aria-label="추정 취소 확률 {gauge_pct:.1f}%, {gauge_label}">'
        f'<div class="risk-gauge-head"><span>추정 취소 위험</span><span class="risk-gauge-label">{gauge_label}</span></div>'
        f'<div class="risk-gauge-track"><div class="risk-gauge-fill" data-risk="{gauge_pct:.1f}" style="--gauge-width:{gauge_pct:.1f}%;--gauge-color:{gauge_color}"></div></div></div>',unsafe_allow_html=True)
    if verdict is None:
        st.info('다음 단계: 상단의 접수 재고 연결을 열어 기준 재고를 제공하세요. 예약 조건은 다시 입력하지 않습니다.')
    elif verdict['accepted']:
        st.success('현재 조건으로 수락 가능 · PMS에 접수하거나 재고를 변경하지 않은 미리보기입니다.')
    else:
        st.warning(REASONS.get(verdict['reason'],verdict['reason']))
    if verdict is not None and verdict['after_max_risk'] is not None:
        minimum=verdict['minimum_adr']
        st.write(f"추가 후 최대 객실 초과확률 **{verdict['after_max_risk']:.2%}** · 상한 **{config.risk_cap:.0%}**")
        if verdict['accepted']:st.write('**현재 단가가 수락 조건을 충족합니다.**')
        elif minimum is not None:st.write(f'**조건부 최소 1박 단가 {minimum:,.2f}** 이상을 검토하세요.')
        else:st.write('**단가 인상만으로 해결할 수 없습니다.** 재고·비용·위험 조건을 먼저 확인하세요.')
        st.caption('최소 단가는 취소 확률·재고·마진을 고정한 하한입니다. 요금 변경의 수요 효과를 보장하지 않습니다.')
        with st.expander('숙박일별 재고와 계산 근거'):
            nightly=verdict['per_night_df'].copy();nightly['숙박일']=nightly['숙박일'].dt.strftime('%Y-%m-%d')
            st.dataframe(nightly.round(2),hide_index=True,width='stretch')
            st.caption(f"기대 한계 공헌이익 하한 {verdict['marginal_profit_lower_bound']:,.2f} · 원자료 금액단위")
    if p>=.6:st.caption('취소 가능성이 높은 예약입니다. 조건 재확인·사전 연락을 검토하세요. 취소 위험과 객실 초과 위험은 서로 다른 지표입니다.')
    if imputed:st.caption(f'미제공 입력 {len(imputed)}개는 학습 대표값으로 보완했습니다. 상세 입력에서 확인하세요.')
    with st.expander('왜 이런 예측인가?'):
        render_explanation(bundle,row,download_key=f'{key}_explanation')
    with st.expander('예약 조건과 사용한 모델 입력'):
        st.write(f"접수일 {pd.Timestamp(request['booking_date']):%Y-%m-%d} · 리드타임 {int(request['lead_time'])}일")
        st.dataframe(pd.DataFrame([{'항목':LABELS.get(c,c),'값':str(v),'대표값 보완':c in imputed} for c,v in row.items()]),hide_index=True,width='stretch')
    return verdict
