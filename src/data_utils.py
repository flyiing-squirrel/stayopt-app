from __future__ import annotations

from pathlib import Path
from typing import Tuple

import pandas as pd


DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "hotel_bookings.csv"

BOOKING_NUM_COLS = [
    "lead_time",
    "arrival_month_num",
    "stays_in_weekend_nights",
    "stays_in_week_nights",
    "adults",
    "children",
    "babies",
    "is_repeated_guest",
    "previous_cancellations",
    "previous_bookings_not_canceled",
    "adr",
    "required_car_parking_spaces",
    "total_of_special_requests",
]

BOOKING_CAT_COLS = [
    "meal",
    "market_segment",
    "distribution_channel",
    "reserved_room_type",
    "deposit_type",
    "customer_type",
]

MONTH_MAP = {
    m: i
    for i, m in enumerate(
        [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ],
        1,
    )
}


def load_cleaned_hotel_data(
    path: Path | str = DEFAULT_DATA_PATH,
    hotel_type: str = "Resort Hotel",
    no_deposit_only: bool = False,
) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["booking_id"] = [f"BK-{i + 1:06d}" for i in range(len(df))]
    df["children"] = df["children"].fillna(0)
    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]

    # Remove invalid records (0 guests, 0 nights, non-positive or extreme outlier ADR)
    df = df[
        (df["total_guests"] > 0)
        & (df["total_nights"] > 0)
        & (df["adr"] > 0)
        & (df["adr"] <= 1000)
    ].copy()

    df["arrival_month_num"] = df["arrival_date_month"].map(MONTH_MAP)
    df["arrival_date"] = pd.to_datetime(
        dict(
            year=df["arrival_date_year"],
            month=df["arrival_month_num"],
            day=df["arrival_date_day_of_month"],
        )
    )
    df["departure_date"] = df["arrival_date"] + pd.to_timedelta(df["total_nights"], unit="D")
    df["booking_date"] = df["arrival_date"] - pd.to_timedelta(df["lead_time"], unit="D")

    if hotel_type in ("Resort Hotel", "City Hotel"):
        df = df[df["hotel"] == hotel_type].copy()

    if no_deposit_only:
        df = df[df["deposit_type"] == "No Deposit"].copy()

    df = df.sort_values(["arrival_date", "lead_time"], ascending=[True, False]).reset_index(drop=True)
    return df


def temporal_split(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Outcome-matured cohorts, conservatively using scheduled departure as maturity.
    No reservation_status_date is used as a feature or admission signal.
    Snapshot features still cannot be certified as historical booking-time values.
    """
    tr = df[df["departure_date"] < "2017-01-01"].reset_index(drop=True)
    va = df[(df["booking_date"] >= "2017-01-01") & (df["departure_date"] < "2017-05-01")].reset_index(drop=True)
    te = df[(df["booking_date"] >= "2017-05-01") & (df["arrival_date"] <= "2017-08-31")].reset_index(drop=True)
    return tr, va, te


def default_scenario_capacity(df_val: pd.DataFrame) -> int:
    """Scenario input derived only from validation nightly occupancy, NOT real capacity."""
    if df_val.empty:
        return 1
    dates = pd.date_range(df_val["arrival_date"].min(), df_val["departure_date"].max() - pd.Timedelta(days=1))
    if len(dates) == 0:
        return 1
    counts = pd.Series(0, index=dates)
    for row in df_val.loc[df_val["is_canceled"] == 0].itertuples():
        nights = pd.date_range(row.arrival_date, row.departure_date, inclusive="left")
        counts.loc[counts.index.intersection(nights)] += 1
    return max(1, int(counts.quantile(0.70)))


REQUIRED_UPLOAD_COLS = [
    "hotel",
    "is_canceled",
    "lead_time",
    "arrival_date_year",
    "arrival_date_month",
    "arrival_date_day_of_month",
    "stays_in_weekend_nights",
    "stays_in_week_nights",
    "adults",
    "adr",
    "market_segment",
    "distribution_channel",
    "deposit_type",
]


def clean_hotel_dataframe(
    df_raw: pd.DataFrame,
    hotel_type: str | None = "Resort Hotel",
    no_deposit_only: bool = False,
) -> pd.DataFrame:
    missing = [c for c in REQUIRED_UPLOAD_COLS if c not in df_raw.columns]
    if missing:
        raise ValueError(f"필수 컬럼이 누락되었습니다: {', '.join(missing)}")

    df = df_raw.copy()
    df["booking_id"] = [f"BK-{i + 1:06d}" for i in range(len(df))]
    for col, default in [
        ("children", 0),
        ("babies", 0),
        ("is_repeated_guest", 0),
        ("previous_cancellations", 0),
        ("previous_bookings_not_canceled", 0),
        ("required_car_parking_spaces", 0),
        ("total_of_special_requests", 0),
        ("meal", "BB"),
        ("reserved_room_type", "A"),
        ("customer_type", "Transient"),
    ]:
        if col not in df.columns:
            df[col] = default
    df["children"] = df["children"].fillna(0)
    df["total_guests"] = df["adults"] + df["children"] + df["babies"]
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    df = df[
        (df["total_guests"] > 0)
        & (df["total_nights"] > 0)
        & (df["adr"] > 0)
        & (df["adr"] <= 1000)
    ].copy()

    if pd.api.types.is_numeric_dtype(df["arrival_date_month"]):
        df["arrival_month_num"] = df["arrival_date_month"].astype(int)
    else:
        df["arrival_month_num"] = df["arrival_date_month"].map(MONTH_MAP)
    df["arrival_date"] = pd.to_datetime(
        dict(
            year=df["arrival_date_year"],
            month=df["arrival_month_num"],
            day=df["arrival_date_day_of_month"],
        )
    )
    df["departure_date"] = df["arrival_date"] + pd.to_timedelta(df["total_nights"], unit="D")
    df["booking_date"] = df["arrival_date"] - pd.to_timedelta(df["lead_time"], unit="D")

    if hotel_type and hotel_type != "전체 호텔" and hotel_type in df["hotel"].unique():
        df = df[df["hotel"] == hotel_type].copy()
    if no_deposit_only:
        df = df[df["deposit_type"] == "No Deposit"].copy()
    return df.sort_values(["arrival_date", "lead_time"], ascending=[True, False]).reset_index(drop=True)


def temporal_split_adaptive(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Use fixed cohorts when available, otherwise mature outcomes before request cutoffs."""
    tr, va, te = temporal_split(df)
    if min(len(tr), len(va), len(te)) >= 30:
        return tr, va, te
    first = pd.Timestamp(df.booking_date.quantile(.60)).normalize()
    second = pd.Timestamp(df.booking_date.quantile(.80)).normalize()
    if first >= second:
        raise ValueError('시간 분리에 필요한 서로 다른 접수일이 부족합니다.')
    tr = df[df.departure_date < first].reset_index(drop=True)
    va = df[(df.booking_date >= first) & (df.departure_date < second)].reset_index(drop=True)
    te = df[df.booking_date >= second].reset_index(drop=True)
    return tr,va,te
