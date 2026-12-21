"""Additive explanations of the uncalibrated raw score, not calibrated % points."""
from dataclasses import dataclass
from time import perf_counter
import numpy as np
import pandas as pd
from scipy.special import expit
from src.data_utils import BOOKING_NUM_COLS

@dataclass
class BookingExplanation:
    method: str
    contributions: pd.DataFrame
    baseline_raw: float
    raw_score: float
    raw_probability: float
    calibrated_probability: float
    elapsed_ms: float


def explain_single_booking(bundle,row):
    started=perf_counter()
    columns=BOOKING_NUM_COLS+bundle.cat_cols_used
    matrix=bundle.preprocessor.transform(pd.DataFrame([{c:row[c] for c in columns}]))
    model=bundle.base_model
    if hasattr(model,'booster_'):
        values=np.asarray(model.booster_.predict(matrix,pred_contrib=True,num_threads=2))[0]
        contributions,baseline=values[:-1],float(values[-1])
        raw=float(model.booster_.predict(matrix,raw_score=True,num_threads=2)[0])
        method='TreeSHAP'
    else:
        contributions=np.asarray(matrix[0])*model.coef_[0]
        baseline=float(model.intercept_[0])
        raw=float(model.decision_function(matrix)[0])
        method='선형 로그오즈 기여'
    if not np.isclose(baseline+contributions.sum(),raw,rtol=1e-7,atol=1e-7):
        raise ValueError('Explanation additivity check failed')
    grouped={c:0. for c in columns}
    for name,value in zip(bundle.preprocessor.get_feature_names_out(),contributions):
        feature=name.split('__',1)[-1]
        original=next((c for c in sorted(columns,key=len,reverse=True) if feature==c or feature.startswith(c+'_')),None)
        if original is None: raise ValueError(f'Unmapped feature: {feature}')
        grouped[original]+=float(value)
    frame=pd.DataFrame([{'feature':c,'contribution':v,'input':str(row[c])} for c,v in grouped.items()])
    frame=frame.iloc[np.argsort(-frame.contribution.abs().to_numpy())].reset_index(drop=True)
    probability=float(expit(raw))
    calibrated=float(bundle.calibrator.transform([probability])[0])
    return BookingExplanation(method,frame,baseline,raw,probability,calibrated,(perf_counter()-started)*1000)
