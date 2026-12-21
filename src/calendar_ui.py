"""Directly selectable native calendar, with continuous occupancy color."""
import calendar
import pandas as pd
import streamlit as st


METRIC_RAMPS={
    '재생 점유율':((249,246,239),(17,54,43)),
    '재생 잔여 객실':((248,245,238),(24,62,92)),
    '예측 초과확률':((253,244,239),(138,42,34)),
    '관측 투숙 객실 수':((249,246,239),(17,54,43)),
    '관측 예약 객실 수':((248,245,238),(24,62,92)),
    '관측 취소 객실 수':((253,244,239),(138,42,34)),
}
OBSERVED_FIELDS={'관측 투숙 객실 수':'observed_stays','관측 예약 객실 수':'observed_requests','관측 취소 객실 수':'observed_canceled'}


def metric_colors(ratio,metric):
    value=max(0.,min(1.,float(ratio)))
    low,high=METRIC_RAMPS[metric]
    rgb=tuple(round(a+(b-a)*value) for a,b in zip(low,high))
    linear=[v/255/12.92 if v/255<=.04045 else ((v/255+.055)/1.055)**2.4 for v in rgb]
    luminance=sum(a*b for a,b in zip(linear,[.2126,.7152,.0722]))
    text='#000000' if (luminance+.05)/.05>=1.05/(luminance+.05) else '#ffffff'
    return '#'+''.join(f'{v:02x}' for v in rgb),text


def occupancy_colors(ratio):
    return metric_colors(ratio,'재생 점유율')


def metric_value(row,metric,capacity):
    if metric in OBSERVED_FIELDS:return float(getattr(row,OBSERVED_FIELDS[metric]))
    if metric=='재생 잔여 객실':return float(row.replay_empty)
    return float(row.predicted_overflow_prob) if metric=='예측 초과확률' else float(row.replay_occupied)/capacity


def select_day(date):
    st.session_state['calendar_selected_date']=date


def move_month(months,delta):
    current=st.session_state.get('inventory_month',months[0])
    index=months.index(current) if current in months else 0
    st.session_state['inventory_month']=months[max(0,min(len(months)-1,index+delta))]


def month_calendar(frame,metric,capacity,*,color_max=None):
    dates=frame.date.dt.strftime('%Y-%m-%d').tolist()
    selected=st.session_state.get('calendar_selected_date')
    if selected not in dates:
        wanted=pd.Timestamp(selected).day if selected else 1
        selected=min(dates,key=lambda x:abs(pd.Timestamp(x).day-wanted))
        st.session_state['calendar_selected_date']=selected
    lookup={r.date.day:r for r in frame.itertuples()}
    month=frame.date.iloc[0];rules=[]
    st.markdown(f'<div class="motion-marker" data-calendar-month="{month:%Y-%m}"></div>',unsafe_allow_html=True)
    limit=color_max if color_max is not None else (capacity if metric=='재생 잔여 객실' else (max(.01,float(frame.predicted_overflow_prob.max())) if metric=='예측 초과확률' else 1.))
    limit=max(float(limit),1e-9)
    for row in frame.itertuples():
        iso=row.date.strftime('%Y-%m-%d');bg,fg=metric_colors(metric_value(row,metric,capacity)/limit,metric)
        outline='outline:3px solid #D4AF6A!important;outline-offset:2px;box-shadow:0 8px 22px rgba(212,175,106,0.38)!important;transform:translateY(-2px);' if iso==selected else ''
        rules.append(f'.st-key-calendar_day_{iso} button{{background:{bg}!important;color:{fg}!important;{outline}}}')
        rules.append(f'.st-key-calendar_day_{iso} button p{{color:{fg}!important;}}')
    st.markdown('''<style>
    .st-key-calendar_grid{background:#FCFBF7;border:1px solid #E5DFD2;border-radius:16px;padding:18px 18px 14px;box-shadow:0 10px 28px rgba(20,42,34,0.06)}
    .st-key-calendar_grid [data-testid="stHorizontalBlock"]{display:grid!important;grid-template-columns:repeat(7,minmax(0,1fr))!important;gap:8px!important}
    .st-key-calendar_grid [data-testid="stColumn"]{width:100%!important;min-width:0!important;flex:1 1 auto!important}
    .st-key-calendar_grid [data-testid="stVerticalBlock"]{gap:8px!important}
    .st-key-calendar_grid button{width:100%;height:84px;border:1px solid rgba(185,175,152,0.48)!important;border-radius:12px!important;padding:8px 10px!important;box-shadow:0 3px 10px rgba(20,42,34,0.05);transition:transform .22s cubic-bezier(.22,1,.36,1),box-shadow .22s ease,border-color .2s ease!important;}
    .st-key-calendar_grid button:hover{transform:translateY(-4px)!important;box-shadow:0 10px 22px rgba(20,42,34,0.14)!important;border:1.5px solid #D4AF6A!important}
    .st-key-calendar_grid button:focus-visible{outline:3px solid #D4AF6A!important;outline-offset:2px!important}
    .st-key-calendar_grid button p{white-space:pre-line!important;text-align:left;line-height:1.45;font-weight:600;font-size:15.5px!important;font-variant-numeric:tabular-nums}
    .calendar-blank{height:84px;border-radius:12px;background:rgba(236,231,220,0.42);border:1px dashed rgba(196,154,82,0.28)}
    .calendar-weekday{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px;padding:7px 0;margin-bottom:4px;background:#F3EFE4;border-radius:9px;border:1px solid #E7E1D2;line-height:1.2}
    .calendar-weekday .wd-en{font-size:10px;font-weight:700;letter-spacing:.14em;color:#8A7A5E}
    .calendar-weekday .wd-ko{font-size:13.5px;font-weight:700;color:#2A4239}
    .calendar-weekday.weekend{background:#F8F2E4;border-color:#E7D8BA}
    .calendar-weekday.weekend .wd-en,.calendar-weekday.weekend .wd-ko{color:#9C7636}
    .occupancy-legend{height:10px;border-radius:999px;margin:14px 0 4px;border:1px solid rgba(185,175,152,0.4)}
    .legend-labels{display:flex;justify-content:space-between;font-size:12.5px;font-weight:600;color:#5A6860;font-variant-numeric:tabular-nums}
    @media(max-width:480px){.st-key-calendar_grid{padding:10px}.st-key-calendar_grid [data-testid="stHorizontalBlock"]{gap:4px!important}
    .st-key-calendar_grid button,.calendar-blank{height:60px;border-radius:8px!important}.st-key-calendar_grid button{padding:4px!important}
    .st-key-calendar_grid button p{font-size:13px!important}}
    </style>'''+ '<style>'+''.join(rules)+'</style>',unsafe_allow_html=True)
    with st.container(key='calendar_grid'):
        cols=st.columns(7)
        for idx,(col,(en,ko)) in enumerate(zip(cols,[('MON','월'),('TUE','화'),('WED','수'),('THU','목'),('FRI','금'),('SAT','토'),('SUN','일')])):
            cls='calendar-weekday weekend' if idx>=5 else 'calendar-weekday'
            col.markdown(f'<div class="{cls}"><span class="wd-en">{en}</span><span class="wd-ko">{ko}</span></div>',unsafe_allow_html=True)
        for week in calendar.Calendar(firstweekday=0).monthdayscalendar(month.year,month.month):
            cols=st.columns(7)
            for col,number in zip(cols,week):
                row=lookup.get(number)
                if number==0 or row is None:
                    col.markdown('<div class="calendar-blank" aria-hidden="true"></div>',unsafe_allow_html=True);continue
                iso=row.date.strftime('%Y-%m-%d')
                amount=metric_value(row,metric,capacity)
                value=f'{amount:.0%}' if metric=='재생 점유율' else (f'{amount:.1%}' if metric=='예측 초과확률' else f'{int(amount)}실')
                prefix='✓ ' if iso==selected else ''
                attention=' !' if getattr(row,'replay_walk_starts',0) else ''
                tooltip=f'{iso} · {metric} {value}'
                col.button(f'{prefix}{number:02d}{attention}\n{value}',key=f'calendar_day_{iso}',width='stretch',
                    help=tooltip,
                    on_click=select_day,args=(iso,))
    low=metric_colors(0,metric)[0];high=metric_colors(1,metric)[0]
    ticks=[f'{limit*x:.1%}' if metric=='예측 초과확률' else (f'{limit*x:.0%}' if metric=='재생 점유율' else f'{limit*x:.0f}실') for x in [0,.25,.5,.75,1]]
    st.markdown(f'<div class="occupancy-legend" style="background:linear-gradient(to right,{low},{high})"></div><div class="legend-labels">'+''.join(f'<span>{x}</span>' for x in ticks)+'</div>',unsafe_allow_html=True)
    st.caption(f'{metric}가 높을수록 진합니다. '+('잔여 객실이 많을수록 진한 파랑입니다. ' if metric=='재생 잔여 객실' else '')+'✓·금색 테두리: 선택 날짜 · !: 재생 이관 발생. 날짜를 누르면 상세가 바뀝니다.')
    return selected
