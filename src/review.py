"""Review projections. No labels/outcomes are read; no original inventory is mutated."""
import pandas as pd
from src.admission import assess_booking
from src.batch import model_request_frame
from src.data_utils import BOOKING_NUM_COLS,BOOKING_CAT_COLS


def review_selection(frame,rows):
    index=rows[0] if rows and 0<=rows[0]<len(frame) else 0
    return frame.iloc[index]


def review_model_row(request,tr,bundle):
    normalized,imputed=model_request_frame(pd.DataFrame([request]),tr,bundle)
    return {c:normalized.iloc[0][c] for c in BOOKING_NUM_COLS+BOOKING_CAT_COLS},imputed


def inventory_before_request(requests,probabilities,state,config,booking_id):
    """Replay accepted predecessors only. The chosen request must not count itself."""
    if state is None:return None
    working=state.fork()
    ordered=requests.copy();ordered['p_cancel']=probabilities
    ordered=ordered.sort_values(['booking_date','booking_id'],kind='stable')
    for row in ordered.itertuples():
        if str(row.booking_id)==str(booking_id):return working
        assess_booking(working,row.booking_id,row.arrival_date,row.total_nights,row.adr,row.p_cancel,
            row.lead_time,config,hotel=row.hotel,commit=True,details=False)
    raise ValueError('선택 예약이 요청 목록에 없습니다.')
