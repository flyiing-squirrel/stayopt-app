"""Vectorized observed nightly counts. Training data are never relabeled as held-out predictions."""
import pandas as pd


def nightly_counts(frame,dates):
    if frame.empty:return pd.Series(0,index=dates,dtype='int64')
    events=pd.concat([pd.Series(1,index=frame.arrival_date),pd.Series(-1,index=frame.departure_date)])
    return events.groupby(level=0).sum().reindex(dates,fill_value=0).cumsum().astype(int)


def observed_nightly_calendar(df,tr,va,te):
    dates=pd.date_range(df.arrival_date.min(),df.departure_date.max())
    out=pd.DataFrame({'date':dates[:-1]})
    for column,frame in [('observed_requests',df),('observed_stays',df[df.is_canceled==0]),('observed_canceled',df[df.is_canceled==1]),('train_rooms',tr),('calibration_rooms',va),('test_rooms',te)]:
        out[column]=nightly_counts(frame,dates).iloc[:-1].to_numpy()
    out['other_rooms']=out.observed_requests-out[['train_rooms','calibration_rooms','test_rooms']].sum(axis=1)
    return out
