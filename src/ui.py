"""Shared presentation tokens; no policy or model calculations live here."""
from html import escape
import calendar
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

TEAL='#285846'
BLUE='#3B70B2'
SLATE='#859185'
ORANGE='#A16D34'
POLICY_LABELS=['무오버부킹 (100%)', '고정 오버부킹 (+15%)', '고정 오버부킹 (+30%)', 'AI 스마트 오버부킹', 'AI 오버부킹 + 고단가 보호']
POLICY_COLORS=[SLATE,'#99B9C8',BLUE,TEAL,ORANGE]
CHART_CONFIG={'displaylogo':False,'modeBarButtonsToRemove':['lasso2d','select2d']}


@st.cache_data(show_spinner=False, max_entries=1)
def _lobby_data_uri() -> str:
    import base64
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / 'static'
    jpg = root / 'hotel-lobby-bg.jpg'
    png = root / 'hotel-lobby-v2.png'
    if jpg.exists():
        return 'data:image/jpeg;base64,' + base64.b64encode(jpg.read_bytes()).decode('ascii')
    if png.exists():
        return 'data:image/png;base64,' + base64.b64encode(png.read_bytes()).decode('ascii')
    return '/app/static/hotel-lobby-v2.png'


def setup_style():
    from pathlib import Path
    data_uri = _lobby_data_uri()
    css = '\n'.join(Path(__file__).with_name(name).read_text(encoding='utf-8') for name in ['stayopt.css', 'entrance.css', 'readability.css', 'luxury_hotel.css'])
    css = css.replace('/app/static/hotel-lobby-v2.png', data_uri)
    st.markdown(f'<style>{css}</style>', unsafe_allow_html=True)
    st.markdown('<div class="entrance-bootstrap" aria-hidden="true"><span>StayOpt</span></div>',unsafe_allow_html=True)
    script = Path(__file__).with_name('experience.js').read_text(encoding='utf-8')
    script = script.replace('/app/static/hotel-lobby-v2.png', data_uri)
    st.iframe(f'<script>{script}</script>', height=1, tab_index=-1, alt='StayOpt 화면 전환 컨트롤러')


def workspace_header(hotel):
    st.session_state['_stayopt_display_hotel'] = str(hotel)
    st.markdown(f"""<div class="lux-masthead">
      <div class="brand-lockup">
        <svg class="brand-mark" viewBox="0 0 32 32" fill="none" aria-hidden="true">
          <path d="M5 29V14a11 11 0 0 1 22 0v15M10 29V15a6 6 0 0 1 12 0v14M3 29h26M16 3v26" stroke="currentColor" stroke-width="1.4"/>
        </svg>
        <div><div class="brand-name">StayOpt</div><div class="brand-descriptor">GRAND HOSPITALITY ATELIER</div></div>
      </div><div class="masthead-tools"><button class="replay-entrance" type="button" aria-label="호텔 입장 연출 다시 보기">입장 연출 다시 보기 ↗</button><div class="masthead-meta">REVENUE CONCIERGE SUITE</div></div>
    </div>""", unsafe_allow_html=True)


def workspace_summary(te, probabilities, capacity, risk, bt=None, margin=0.7, walk_mult=2.0, model_label='LightGBM'):
    hotel = st.session_state.get('_stayopt_display_hotel', 'Resort Hotel')
    high_risk = int((pd.Series(probabilities) >= .6).sum())
    if bt is not None:
        from src.optimizer import POLICIES, AI_POLICY
        ai = bt.metrics_by_policy[AI_POLICY]
        base = bt.metrics_by_policy[POLICIES[0]]
        gain = ai['rev'] - base['rev']
        gain_pct = (gain / base['rev'] * 100) if base['rev'] else 0.0
        model_short = 'LightGBM' if 'LightGBM' in str(model_label) else 'Logistic'
        first_stat = (
            'AI CONTRIBUTION',
            'AI 추정 공헌이익',
            f"{ai['rev']:,.0f}",
            '',
            f'기준 대비 {gain:+,.0f} ({gain_pct:+.1f}%) · {model_short}',
            'attention',
        )
        walk_note = f"재생 Walk {ai['walks']:,}건 · 일별 초과확률"
    else:
        first_stat = ('RESERVATIONS', '분석 대상 예약', f'{len(te):,}', '건', '과거 테스트 코호트', '')
        walk_note = '일별 잠재 객실 초과확률'
    stats = [
        first_stat,
        ('PRIORITY ALERT', '우선 확인 대상', f'{high_risk:,}', '건', f'전체 {len(te):,}건 중 취소 60% 이상', ''),
        ('ROOM INVENTORY', '시나리오 객실 용량', f'{capacity:,}', '실 / 일', f'마진 {int(round(margin * 100))}% · Walk {walk_mult:.2f}배', ''),
        ('RISK CEILING', '예측 위험 상한', f'{risk:.0%}', '', walk_note, ''),
    ]
    def count_markup(value):
        target = value.replace(',', '').replace('%', '')
        suffix = '%' if '%' in value else ''
        return f'<span data-count="{target}" data-suffix="{suffix}">{value}</span>'
    cells = ''.join(
        f'<div class="lux-kpi-cell {tone}"><div class="lux-kpi-kicker">{kicker}</div>'
        f'<div class="lux-kpi-label">{label}</div>'
        f'<div class="lux-kpi-value">{count_markup(value)}<small>{unit}</small></div>'
        f'<div class="lux-kpi-note">{note}</div></div>'
        for kicker, label, value, unit, note, tone in stats
    )
    st.markdown(f"""<section class="lux-hero-stage" role="group" aria-label="호텔 운영 개요">
      <div class="lux-hero-editorial">
        <div class="lux-eyebrow-row">
          <span class="lux-property-pill">{escape(str(hotel))}</span>
          <span class="lux-edition-tag">PRIVATE REVENUE CONCIERGE</span>
        </div>
        <h1>예약 검토와 객실 운영</h1>
        <div class="lux-gold-rule"></div>
        <p class="lux-hero-lead">AI 취소 확률 예측과 연박 객실 재고를 결합해 공실 손실과 초과 예약 리스크의 균형을 설계합니다. 과거 예약 데이터 기반 시나리오 아틀리에입니다.</p>
      </div>
      <div class="lux-kpi-glass">
        <div class="lux-kpi-header">
          <span class="lux-kpi-title">EXECUTIVE FOLIO SUMMARY</span>
          <span class="lux-kpi-sub">실시간 시나리오 지표</span>
        </div>
        <div class="lux-kpi-grid">{cells}</div>
      </div>
    </section>""", unsafe_allow_html=True)


def chips(items):
    st.markdown('<div class="context">'+''.join(f'<span class="chip {"emphasis" if i==0 else ""}">{escape(str(item))}</span>' for i,item in enumerate(items))+'</div>',unsafe_allow_html=True)


def decision(title, body):
    st.markdown(f'<div class="decision"><div class="eyebrow">SCENARIO REVIEW</div><strong>{escape(title)}</strong><p>{escape(body)}</p></div>',unsafe_allow_html=True)


def chart(fig, height=320, key=None):
    fig.update_layout(template='plotly_white',height=height,font=dict(family='Malgun Gothic, sans-serif',color='#203D34',size=14),
        margin=dict(l=8,r=16,t=24,b=16),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
        legend=dict(orientation='h',yanchor='bottom',y=1.02,x=0,title=None),hovermode='x unified',
        colorway=POLICY_COLORS)
    fig.update_xaxes(showgrid=False,zeroline=False)
    fig.update_yaxes(gridcolor='#E7E7DC',zeroline=False)
    st.plotly_chart(fig,width='stretch',config=CHART_CONFIG,key=key)

