"""Separate retrospective feature research. Does not replace the deployed model."""
import numpy as np
import pandas as pd
from src.data_utils import BOOKING_NUM_COLS,BOOKING_CAT_COLS

class FeatureBuilder:
    def fit(self,train):
        self.countries=tuple(train.country.fillna('Unknown').astype(str).value_counts().head(15).index)
        self.agents=tuple(self.agent_ids(train).value_counts().head(20).index)
        return self

    @staticmethod
    def agent_ids(df):
        return df.agent.map(lambda x:'None' if pd.isna(x) else str(int(x)))

    def transform(self,df):
        out=df.copy()
        people=(out.adults+out.children.fillna(0)+out.babies).clip(lower=1)
        previous=out.previous_cancellations+out.previous_bookings_not_canceled
        out['adr_per_person']=out.adr/people
        out['prev_cancel_ratio']=out.previous_cancellations/previous.where(previous>0,1)
        out['has_history']=(previous>0).astype(int)
        out['arrival_dayofweek']=out.arrival_date.dt.dayofweek
        out['weekend_ratio']=out.stays_in_weekend_nights/out.total_nights
        countries=out.country.fillna('Unknown').astype(str)
        out['country_group']=countries.where(countries.isin(self.countries),'Other')
        out.loc[countries=='Unknown','country_group']='Unknown'
        agent=self.agent_ids(out)
        out['has_agent']=(agent!='None').astype(int)
        out['agent_group']=agent.where(agent.isin(self.agents),'Other')
        return out


def feature_columns(variant):
    num=list(BOOKING_NUM_COLS);cat=list(BOOKING_CAT_COLS)
    derived=['adr_per_person','prev_cancel_ratio','has_history','arrival_dayofweek','weekend_ratio']
    if variant=='baseline':return num,cat
    if variant=='derived':return num+derived,cat
    if variant=='extended':return num+derived+['has_agent'],cat+['country_group','agent_group']
    if variant=='timing_cautious':
        return [x for x in num if x not in ['adr','required_car_parking_spaces','total_of_special_requests']]+derived[1:]+['has_agent'],[x for x in cat if x not in ['deposit_type','meal']]+['country_group','agent_group']
    raise ValueError('Unknown experimental variant')
