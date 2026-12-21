"""Observed channel exposure and scenario presets (not causal loss estimates)."""
import pandas as pd

PRESETS={'안전 우선':2,'균형 운영':5,'수익 탐색':10}


def channel_cancellation_analysis(df, channel='market_segment'):
    if channel not in ('market_segment','distribution_channel'):
        raise ValueError('Unsupported channel dimension')
    data=df.copy()
    data['potential_value']=data.adr*data.total_nights
    data['canceled_value']=data.potential_value*data.is_canceled
    data['canceled_count']=data.is_canceled
    data[channel]=data[channel].fillna('미상')
    result=data.groupby(channel,dropna=False).agg(
        reservations=('is_canceled','size'),cancellations=('canceled_count','sum'),
        average_adr=('adr','mean'),average_nights=('total_nights','mean'),
        potential_booking_value=('potential_value','sum'),canceled_potential_value=('canceled_value','sum')).reset_index()
    result['cancel_rate']=result.cancellations/result.reservations
    result['canceled_value_ratio']=result.canceled_potential_value/result.potential_booking_value.where(result.potential_booking_value>0)
    return result.rename(columns={channel:'channel'}).sort_values('canceled_potential_value',ascending=False).reset_index(drop=True)
