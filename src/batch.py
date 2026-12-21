"""Prospective prediction and sequential planning; never reads is_canceled."""
import numpy as np
import pandas as pd
from src.data_utils import BOOKING_NUM_COLS
from src.admission import assess_booking


def model_request_frame(requests,tr,bundle):
    columns=BOOKING_NUM_COLS+bundle.cat_cols_used
    frame=requests.copy();imputed=[]
    for c in columns:
        if c not in frame:
            frame[c]=tr[c].median() if c in BOOKING_NUM_COLS else tr[c].mode().iloc[0]
            imputed.append(c)
        elif frame[c].isna().any():
            frame[c]=frame[c].fillna(tr[c].median() if c in BOOKING_NUM_COLS else tr[c].mode().iloc[0])
            imputed.append(c)
    frame['arrival_month_num']=requests.arrival_date.dt.month
    # If only total nights were provided, derive the calendar weekday/weekend split.
    for index,row in requests.iterrows():
        stay=pd.date_range(row.arrival_date,periods=int(row.total_nights))
        frame.loc[index,'stays_in_weekend_nights']=sum(stay.dayofweek>=5)
        frame.loc[index,'stays_in_week_nights']=sum(stay.dayofweek<5)
    numeric=frame[BOOKING_NUM_COLS].apply(pd.to_numeric,errors='raise')
    if not np.isfinite(numeric).all().all():raise ValueError('모델 입력에 유효하지 않은 수치가 있습니다.')
    frame[BOOKING_NUM_COLS]=numeric
    return frame,sorted(set(imputed)-{'arrival_month_num','stays_in_week_nights','stays_in_weekend_nights'})


def predict_requests(requests,tr,bundle):
    frame,imputed=model_request_frame(requests,tr,bundle)
    cols=BOOKING_NUM_COLS+bundle.cat_cols_used
    matrix=bundle.preprocessor.transform(frame[cols])
    probabilities=bundle.calibrator.transform(bundle.base_model.predict_proba(matrix)[:,1])
    return np.asarray(probabilities),imputed


def score_requests(requests,probabilities,state,config,*,sequential=True):
    if requests.booking_id.duplicated().any():raise ValueError('Duplicate request IDs')
    probs=np.asarray(probabilities)
    if probs.shape!=(len(requests),) or not np.isfinite(probs).all() or ((probs<0)|(probs>1)).any():raise ValueError('Invalid probabilities')
    ordered=requests.copy();ordered['p_cancel']=probs
    ordered=ordered.sort_values(['booking_date','booking_id'],kind='stable')
    working=state.fork() if state is not None else None
    rows=[]
    for row in ordered.itertuples():
        result=dict(booking_id=row.booking_id,booking_date=row.booking_date,arrival_date=row.arrival_date,
            departure_date=row.departure_date,adr=row.adr,p_cancel=row.p_cancel,
            risk_level='높음' if row.p_cancel>=.6 else ('중간' if row.p_cancel>=.3 else '낮음'),preview_only=True)
        if not sequential:
            result.update(status='scored_only',reason='inventory_not_changed',minimum_adr=None)
        elif working is None:
            result.update(status='unavailable',reason='inventory_required',minimum_adr=None)
        else:
            verdict=assess_booking(working,row.booking_id,row.arrival_date,row.total_nights,row.adr,row.p_cancel,
                row.lead_time,config,hotel=row.hotel,commit=True,details=False)
            result.update({k:v for k,v in verdict.items() if k!='per_night_df'})
        rows.append(result)
    return pd.DataFrame(rows),working
