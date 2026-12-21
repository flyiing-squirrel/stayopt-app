"""One pure admission rule for retrospective replay and prospective scenarios."""
from dataclasses import dataclass,field
from copy import deepcopy
import math
import re
import numpy as np
import pandas as pd
from src.yield_control import PriceProtection,opportunity_cost


def day(value):
    if isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',value) is None:
        raise ValueError('Date strings must use YYYY-MM-DD')
    value=pd.Timestamp(value)
    if pd.isna(value) or value.tzinfo is not None or value!=value.normalize():
        raise ValueError('Dates must be valid timezone-free calendar dates')
    return value.normalize()

@dataclass
class InventoryState:
    capacities: dict
    pmfs: dict = field(default_factory=dict)
    booked: dict = field(default_factory=dict)
    seen: set = field(default_factory=set)
    hotel: str | None = None
    as_of: pd.Timestamp | None = None
    label: str = 'explicit empty scenario'
    version: int = 0

    def __post_init__(self):
        if any(not np.isfinite(v) or int(v)!=v or v<1 for v in self.capacities.values()):
            raise ValueError('Every capacity must be a positive integer')
        self.capacities={day(k):int(v) for k,v in self.capacities.items()}
        self.pmfs={day(k):v for k,v in self.pmfs.items()}
        self.booked={day(k):v for k,v in self.booked.items()}
        if not self.capacities: raise ValueError('At least one known capacity date is required')
        if self.as_of is not None:self.as_of=day(self.as_of)
        for date in self.capacities:
            self.pmfs.setdefault(date,np.array([1.]))
            self.booked.setdefault(date,0)
            pmf=np.asarray(self.pmfs[date],dtype=float)
            if pmf.ndim!=1 or len(pmf)==0 or not np.isfinite(pmf).all() or (pmf<0).any() or not np.isclose(pmf.sum(),1):
                raise ValueError('Invalid inventory probability distribution')
            if int(self.booked[date])!=self.booked[date] or self.booked[date]<0:
                raise ValueError('Invalid existing booking count')
            self.pmfs[date]=pmf

    @classmethod
    def empty(cls,start,end,capacity,**kwargs):
        if not np.isfinite(capacity) or int(capacity)!=capacity or capacity<1:raise ValueError('Invalid capacity')
        return cls({d:int(capacity) for d in pd.date_range(day(start),day(end))},**kwargs)

    def fork(self):return deepcopy(self)


@dataclass(frozen=True)
class AdmissionConfig:
    margin: float = .7
    walk_cost: float = 2.
    risk_cap: float = .05
    price_protection: PriceProtection | None = None
    booking_ratio: float | None = None

    def __post_init__(self):
        if not all(np.isfinite(x) for x in (self.margin,self.walk_cost,self.risk_cap)) or not 0<=self.margin<=1 or self.walk_cost<0 or not 0<=self.risk_cap<=1:
            raise ValueError('Invalid margin/cost/risk configuration')
        if self.booking_ratio is not None and (not np.isfinite(self.booking_ratio) or self.booking_ratio<1):
            raise ValueError('Invalid booking ratio')


def assess_booking(state,booking_id,arrival_date,total_nights,adr,p_cancel,lead_time,config,
                   *,hotel=None,commit=False,details=True):
    start=day(arrival_date)
    values=(total_nights,adr,p_cancel,lead_time)
    if not all(np.isfinite(x) for x in values) or int(total_nights)!=total_nights or total_nights<1 or adr<=0 or not 0<=p_cancel<=1 or lead_time<0 or int(lead_time)!=lead_time:
        raise ValueError('Invalid booking dates/nights/ADR/probability/lead time')
    dates=list(pd.date_range(start,periods=int(total_nights)))
    q=1-float(p_cancel)
    result=dict(accepted=False,status='unavailable',reason='',minimum_adr=None,quote_status='unavailable',
        before_max_risk=None,after_max_risk=None,failure_bound=None,marginal_profit_lower_bound=None,
        expected_protection_cost=None,protected_nights=0,state_version=state.version,per_night_df=None)
    request_date=start-pd.Timedelta(days=int(lead_time))
    if str(booking_id) in state.seen:result['reason']='duplicate_booking_id';return result
    if state.hotel is not None and hotel is not None and str(hotel)!=state.hotel:result['reason']='hotel_mismatch';return result
    if state.as_of is not None and request_date<state.as_of:result['reason']='before_inventory_snapshot';return result
    if any(d not in state.capacities for d in dates):result['reason']='unknown_inventory_horizon';return result
    settings=config.price_protection
    if settings is not None and settings.fitted_until is not None and pd.Timestamp(settings.fitted_until)>=request_date:
        result['reason']='price_reference_not_available';return result
    proposed=[];rows=[];full=[];occ=[]
    for d in dates:
        pmf=state.pmfs[d];cap=state.capacities[d]
        candidate=np.convolve(pmf,[1-q,q]);proposed.append(candidate)
        before=float(pmf[cap+1:].sum());after=float(candidate[cap+1:].sum())
        expectation=float(np.dot(np.arange(len(pmf)),pmf));occ.append(expectation)
        full.append(float(pmf[cap:].sum()))
        rows.append({'숙박일':d,'기존 예측 점유(실)':expectation,'추가 후 예측 점유(실)':expectation+q,
            '기존 초과확률(%)':100*before,'추가 후 초과확률(%)':100*after})
    before=max(r['기존 초과확률(%)']/100 for r in rows)
    after=max(r['추가 후 초과확률(%)']/100 for r in rows)
    failure=min(1.,sum(full))
    coefficient=q*total_nights*(config.margin*(1-failure)-config.walk_cost*failure)
    cost=0.;protected=0
    if settings is not None:
        # Capacity may differ by stay date; sum the same per-night protection rule.
        for d,expectation in zip(dates,occ):
            value,count=opportunity_cost(settings,[expectation],state.capacities[d],lead_time,config.margin,q)
            cost+=value;protected+=count
    profit=coefficient*adr
    risk_ok=after<=config.risk_cap+1e-12
    limit_ok=config.booking_ratio is None or all(state.booked[d]+1<=math.floor(state.capacities[d]*config.booking_ratio) for d in dates)
    profit_ok=config.booking_ratio is not None or profit>0
    price_ok=settings is None or profit+1e-10>=cost
    accepted=bool(risk_ok and limit_ok and profit_ok and price_ok)
    reason='accepted' if accepted else ('risk' if not risk_ok else ('booking_limit' if not limit_ok else (
        'nonpositive_expected_margin' if not profit_ok else 'price_protection')))
    quote_status='finite'
    minimum=None
    if not risk_ok:quote_status='risk_not_repairable_at_fixed_probability'
    elif not limit_ok:quote_status='booking_limit_not_repairable_by_price'
    elif coefficient<=0:quote_status='no_positive_profit_coefficient'
    else:
        minimum=max(.01,math.ceil((cost/coefficient-1e-10)*100)/100)
    result.update(accepted=accepted,status='accepted' if accepted else 'rejected',reason=reason,
        minimum_adr=minimum,quote_status=quote_status,before_max_risk=before,after_max_risk=after,
        failure_bound=failure,marginal_profit_lower_bound=profit,expected_protection_cost=cost,
        protected_nights=protected,per_night_df=pd.DataFrame(rows) if details else None)
    if commit:
        state.seen.add(str(booking_id));state.version+=1
        if accepted:
            for d,pmf in zip(dates,proposed):state.pmfs[d]=pmf;state.booked[d]+=1
    return result
