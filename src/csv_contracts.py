"""Column mapping and validated contracts for history, requests, and inventory."""
import numpy as np
import pandas as pd
from src.admission import day,InventoryState
from src.data_utils import BOOKING_NUM_COLS,BOOKING_CAT_COLS,MONTH_MAP

ALIASES={
'booking_id':['booking_id','reservation_id','예약번호','예약ID'],
'hotel':['hotel','호텔','호텔명'], 'arrival_date':['arrival_date','check_in','도착일','체크인일'],
'departure_date':['departure_date','check_out','체크아웃일'], 'total_nights':['total_nights','nights','숙박일수','박수'],
'lead_time':['lead_time','리드타임'], 'request_date':['request_date','booking_date','접수일','예약일'],
'adr':['adr','rate','단가','객실단가','총액'], 'is_canceled':['is_canceled','취소여부','상태'],
'date':['date','숙박일'], 'capacity':['capacity','객실수','용량'],
'confirmed_rooms':['confirmed_rooms','확정객실수','기존점유'],
}


def auto_mapping(columns):
    return {field:next((c for c in columns if str(c).lower() in [x.lower() for x in aliases]),None)
            for field,aliases in ALIASES.items()}


def read_csv_bytes(payload):
    from io import BytesIO
    for encoding in ('utf-8-sig','cp949'):
        try:return pd.read_csv(BytesIO(payload),encoding=encoding,dtype=str)
        except UnicodeDecodeError:continue
    raise ValueError('UTF-8 또는 CP949 CSV만 지원합니다.')


def normalize_requests(raw,mapping,*,hotel='Hotel',amount_kind='nightly',as_of=None,history=False,status_values=None):
    if raw.empty:raise ValueError('CSV가 비어 있습니다.')
    used=[v for v in mapping.values() if v is not None]
    if len(used)!=len(set(used)):raise ValueError('한 원본 컬럼을 여러 항목에 중복 연결할 수 없습니다.')
    def read(name,required=False):
        col=mapping.get(name)
        if col is None:
            if required:raise ValueError(f'{name} 컬럼 연결이 필요합니다.')
            return None
        if col not in raw:raise ValueError(f'원본 컬럼 없음: {col}')
        return raw[col]
    result=pd.DataFrame(index=raw.index)
    arrival=read('arrival_date')
    if arrival is not None:
        result['arrival_date']=arrival.map(day)
    elif all(c in raw for c in ['arrival_date_year','arrival_date_month','arrival_date_day_of_month']):
        month=raw.arrival_date_month.map(lambda x:MONTH_MAP.get(x,x))
        result['arrival_date']=pd.to_datetime(dict(year=raw.arrival_date_year,month=month,day=raw.arrival_date_day_of_month))
    else:raise ValueError('도착일을 연결해 주세요.')
    nights=read('total_nights');departure=read('departure_date')
    if departure is not None:
        derived=(departure.map(day)-result.arrival_date).dt.days
        if nights is not None and not np.array_equal(pd.to_numeric(nights),derived):raise ValueError('박수와 체크아웃일이 다릅니다.')
        nights=derived
    if nights is None and all(c in raw for c in ['stays_in_week_nights','stays_in_weekend_nights']):
        nights=pd.to_numeric(raw.stays_in_week_nights)+pd.to_numeric(raw.stays_in_weekend_nights)
    if nights is None:raise ValueError('숙박일수 또는 체크아웃일을 연결해 주세요.')
    result['total_nights']=pd.to_numeric(nights,errors='raise')
    lead=read('lead_time');request=read('request_date')
    if request is not None:
        derived=(result.arrival_date-request.map(day)).dt.days
        if lead is not None and not np.array_equal(pd.to_numeric(lead),derived):raise ValueError('접수일과 리드타임이 다릅니다.')
        lead=derived
    if lead is None:
        if as_of is None:raise ValueError('리드타임 또는 접수일이 필요합니다.')
        lead=(result.arrival_date-day(as_of)).dt.days
    result['lead_time']=pd.to_numeric(lead,errors='raise')
    result['adr']=pd.to_numeric(read('adr',True),errors='raise')
    if amount_kind=='total':result['adr']=result.adr/result.total_nights
    elif amount_kind!='nightly':raise ValueError('단가/총액 의미를 지정해 주세요.')
    ids=read('booking_id',not history)
    result['booking_id']=ids.astype(str).str.strip() if ids is not None else [f'HIST-{i:06}' for i in range(len(raw))]
    if ids is not None and ids.isna().any():raise ValueError('예약 ID가 비어 있습니다.')
    if result.booking_id.duplicated().any() or (result.booking_id=='').any():raise ValueError('예약 ID가 중복되거나 비어 있습니다.')
    hotels=read('hotel')
    result['hotel']=hotels.astype(str).str.strip() if hotels is not None else hotel
    if result.hotel.nunique()!=1 or result.hotel.isin(['','nan']).any():raise ValueError('하나의 호텔만 입력해 주세요.')
    for c in ['adr','total_nights','lead_time']:
        if not np.isfinite(result[c]).all():raise ValueError(f'{c}: 유효하지 않은 수치')
    if (result.adr<=0).any() or (result.total_nights<1).any() or (result.total_nights%1!=0).any() or (result.lead_time<0).any() or (result.lead_time%1!=0).any():
        raise ValueError('양수 단가·정수 숙박일수·0 이상 정수 리드타임이 필요합니다.')
    result['departure_date']=result.arrival_date+pd.to_timedelta(result.total_nights,unit='D')
    result['booking_date']=result.arrival_date-pd.to_timedelta(result.lead_time,unit='D')
    # Forward only allowlisted model inputs; never targets or reservation_status.
    for c in BOOKING_NUM_COLS+BOOKING_CAT_COLS:
        if c in raw and c not in result:
            result[c]=pd.to_numeric(raw[c],errors='raise') if c in BOOKING_NUM_COLS else raw[c]
    if history:
        statuses=read('is_canceled',True)
        values=status_values if status_values is not None else {'0':0,'1':1}
        result['is_canceled']=statuses.astype(str).str.strip().map(values)
        if result.is_canceled.isna().any():raise ValueError('매핑하지 않은 취소 상태값이 있습니다.')
        result['arrival_date_year']=result.arrival_date.dt.year
        result['arrival_date_month']=result.arrival_date.dt.month
        result['arrival_date_day_of_month']=result.arrival_date.dt.day
        result['stays_in_week_nights']=result.get('stays_in_week_nights',result.total_nights)
        result['stays_in_weekend_nights']=result.get('stays_in_weekend_nights',0)
        if not (result.stays_in_week_nights+result.stays_in_weekend_nights==result.total_nights).all():
            raise ValueError('주중·주말 박수 합계가 전체 박수와 다릅니다.')
        for c in ['market_segment','distribution_channel','deposit_type']:result[c]=result.get(c,'Unknown')
        result['adults']=result.get('adults',2)
    return result.reset_index(drop=True)


def inventory_from_csv(raw,mapping,*,as_of,hotel):
    hotel_col=next((c for c in ('hotel','호텔','호텔명') if c in raw),None)
    if hotel_col is not None and (raw[hotel_col].astype(str)!=str(hotel)).any():
        raise ValueError('재고 CSV의 호텔이 신규 요청 호텔과 다릅니다.')
    required=['date','capacity','confirmed_rooms']
    if any(not mapping.get(c) for c in required):raise ValueError('숙박일·용량·확정 객실 수 연결이 필요합니다.')
    data=raw[[mapping[c] for c in required]].copy();data.columns=required
    data['date']=data.date.map(day)
    if data.date.duplicated().any():raise ValueError('재고 숙박일이 중복되었습니다.')
    for c in ['capacity','confirmed_rooms']:
        data[c]=pd.to_numeric(data[c],errors='raise')
        if not np.isfinite(data[c]).all() or (data[c]%1!=0).any() or (data[c]<0).any():raise ValueError('재고는 0 이상 정수여야 합니다.')
    if (data.capacity<1).any():raise ValueError('용량은 1 이상이어야 합니다.')
    if (data.date<day(as_of)).any():raise ValueError('기준일 이전의 재고 날짜가 있습니다.')
    pmfs={r.date:np.r_[np.zeros(int(r.confirmed_rooms)),1.] for r in data.itertuples()}
    return InventoryState(dict(zip(data.date,data.capacity)),pmfs,dict(zip(data.date,data.confirmed_rooms)),
        hotel=hotel,as_of=day(as_of),label='user supplied; confirmed rooms conservatively treated as certain show')
