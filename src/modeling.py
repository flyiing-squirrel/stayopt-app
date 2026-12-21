from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data_utils import BOOKING_CAT_COLS, BOOKING_NUM_COLS


@dataclass
class CancellationModelBundle:
    model_label: str
    preprocessor: ColumnTransformer
    base_model: object
    calibrator: IsotonicRegression
    cat_cols_used: List[str]
    test_probs_raw: np.ndarray
    test_probs_cal: np.ndarray
    auc_raw: float
    auc_cal: float
    brier_raw: float
    brier_cal: float
    calib_raw_df: pd.DataFrame
    calib_cal_df: pd.DataFrame
    feature_importance_df: pd.DataFrame


def train_calibrated_cancellation_model(
    df_train: pd.DataFrame,
    df_val: pd.DataFrame,
    df_test: pd.DataFrame,
    model_type: str = "lightgbm",
    no_deposit_only: bool = False,
    random_state: int = 42,
) -> CancellationModelBundle:
    if model_type not in ('lightgbm','logistic'):
        raise ValueError('Unknown model type')
    if any(frame.empty or frame.is_canceled.nunique()!=2 for frame in (df_train,df_val,df_test)):
        raise ValueError('학습·보정·테스트 각각에 취소와 비취소 예약이 모두 필요합니다.')
    cat_cols = [c for c in BOOKING_CAT_COLS if not (no_deposit_only and c == "deposit_type")]
    feat_cols = BOOKING_NUM_COLS + cat_cols

    pre = ColumnTransformer(
        [
            ("num", StandardScaler(), BOOKING_NUM_COLS),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
        ]
    )
    X_tr = pre.fit_transform(df_train[feat_cols])
    X_va = pre.transform(df_val[feat_cols])
    X_te = pre.transform(df_test[feat_cols])

    y_tr = df_train["is_canceled"].values.astype(int)
    y_va = df_val["is_canceled"].values.astype(int)
    y_te = df_test["is_canceled"].values.astype(int)

    if model_type == "lightgbm":
        clf = LGBMClassifier(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.05,
            min_child_samples=50,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=random_state,
            verbose=-1,
            n_jobs=2,
        )
        label = "Calibrated LightGBM"
    else:
        clf = LogisticRegression(max_iter=500, random_state=random_state)
        label = "Calibrated Logistic Regression"

    clf.fit(X_tr, y_tr)
    p_va_raw = clf.predict_proba(X_va)[:, 1]
    p_te_raw = clf.predict_proba(X_te)[:, 1]

    iso = IsotonicRegression(out_of_bounds="clip").fit(p_va_raw, y_va)
    p_te_cal = iso.transform(p_te_raw)

    # Calibration curves on Test (stored separately since isotonic ties may yield fewer bins)
    prob_true_raw, prob_pred_raw = calibration_curve(y_te, p_te_raw, n_bins=10, strategy="quantile")
    prob_true_cal, prob_pred_cal = calibration_curve(y_te, p_te_cal, n_bins=10, strategy="quantile")
    calib_raw_df = pd.DataFrame({"예측 확률": prob_pred_raw, "실제 취소율": prob_true_raw})
    calib_cal_df = pd.DataFrame({"예측 확률": prob_pred_cal, "실제 취소율": prob_true_cal})

    # Feature importance summary (aggregated back to original column names)
    feat_names_out = list(pre.get_feature_names_out())
    if hasattr(clf, "feature_importances_"):
        raw_imp = clf.feature_importances_.astype(float)
    else:
        raw_imp = np.abs(clf.coef_[0]).astype(float)

    agg_imp: Dict[str, float] = {}
    for fname, val in zip(feat_names_out, raw_imp):
        clean = fname.replace("num__", "").replace("cat__", "")
        orig_col = next((c for c in feat_cols if clean == c or clean.startswith(c + "_")), clean)
        agg_imp[orig_col] = agg_imp.get(orig_col, 0.0) + float(val)

    total_imp = sum(agg_imp.values()) or 1.0
    fi_df = (
        pd.DataFrame(
            [
                {"변수": k, "중요도(%)": round(v / total_imp * 100.0, 2)}
                for k, v in agg_imp.items()
            ]
        )
        .sort_values("중요도(%)", ascending=False)
        .reset_index(drop=True)
    )

    return CancellationModelBundle(
        model_label=label,
        preprocessor=pre,
        base_model=clf,
        calibrator=iso,
        cat_cols_used=cat_cols,
        test_probs_raw=p_te_raw,
        test_probs_cal=p_te_cal,
        auc_raw=float(roc_auc_score(y_te, p_te_raw)),
        auc_cal=float(roc_auc_score(y_te, p_te_cal)),
        brier_raw=float(brier_score_loss(y_te, p_te_raw)),
        brier_cal=float(brier_score_loss(y_te, p_te_cal)),
        calib_raw_df=calib_raw_df,
        calib_cal_df=calib_cal_df,
        feature_importance_df=fi_df,
    )


def predict_single_booking(
    bundle: CancellationModelBundle,
    booking_row: Dict[str, object],
) -> float:
    feat_cols = BOOKING_NUM_COLS + bundle.cat_cols_used
    df_one = pd.DataFrame([{c: booking_row[c] for c in feat_cols}])
    X_one = bundle.preprocessor.transform(df_one)
    p_raw = bundle.base_model.predict_proba(X_one)[:, 1]
    p_cal = bundle.calibrator.transform(p_raw)
    return float(p_cal[0])
