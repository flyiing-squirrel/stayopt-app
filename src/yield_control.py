"""Validation-fitted price protection heuristic, not an optimal bid-price solver."""
from dataclasses import dataclass,asdict
import numpy as np
import pandas as pd

@dataclass(frozen=True)
class PriceProtection:
    global_adr: float = 0.0
    lead_bucket_adrs: tuple = ()
    occupancy_trigger: float = 0.80
    quantile: float = 0.60
    horizon_days: int = 14
    sample_count: int = 0
    fitted_until: str | None = None

    def nightly_adr(self,lead_time):
        bucket=lead_bucket(lead_time)
        return dict(self.lead_bucket_adrs).get(bucket,self.global_adr)

    def as_dict(self): return asdict(self)


def lead_bucket(days):
    return '0-7' if days<=7 else ('8-30' if days<=30 else '31+')


def fit_price_protection(validation,occupancy_trigger=.8,quantile=.6,min_bucket_size=30):
    if validation.empty or not 0<occupancy_trigger<=1 or not 0<=quantile<=1:
        raise ValueError('Nonempty validation and valid protection settings required')
    data=validation.loc[np.isfinite(validation.adr)&(validation.adr>0)].copy()
    if data.empty: raise ValueError('No positive validation ADR')
    data['lead_bucket']=data.lead_time.map(lead_bucket)
    buckets=tuple((str(k),float(g.adr.quantile(quantile))) for k,g in data.groupby('lead_bucket') if len(g)>=min_bucket_size)
    return PriceProtection(float(data.adr.quantile(quantile)),buckets,occupancy_trigger,quantile,14,
        len(data),str(data.departure_date.max().date()))


def opportunity_cost(settings,nightly_expected_occupancy,capacity,lead_time,margin_rate,p_show):
    """Expected cost of scarce room nights. No future requests or outcome labels used."""
    pressure=np.asarray(nightly_expected_occupancy)/capacity
    time_factor=min(1.,max(0.,lead_time)/settings.horizon_days)
    protected=pressure>=settings.occupancy_trigger
    # The quote is a validation ADR quantile. Only currently scarce nights are protected.
    nightly_bid=np.where(protected,settings.nightly_adr(lead_time)*margin_rate*time_factor,0.)
    return float(p_show*nightly_bid.sum()),int(protected.sum())
