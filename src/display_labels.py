"""Display-only translations; original category codes remain model inputs."""
CATEGORIES={'Online TA':'온라인 여행사','Offline TA/TO':'오프라인 여행사','Direct':'직접 예약',
'Corporate':'기업 예약','Groups':'단체','Complementary':'초청·무상','Aviation':'항공사',
'TA/TO':'여행사·투어사','GDS':'글로벌 유통망','Undefined':'미분류',
'No Deposit':'보증금 없음','Non Refund':'환불 불가 보증금','Refundable':'환불 가능 보증금'}
def category_label(value):
    return f'{CATEGORIES[value]} ({value})' if value in CATEGORIES else str(value)
