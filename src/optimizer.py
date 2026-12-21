from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd
from src.yield_control import PriceProtection
from src.admission import InventoryState,AdmissionConfig,assess_booking

POLICIES = ['오버부킹 없음 (기준)', '고정 +15% (공통 위험제약)',
            '고정 +30% (공통 위험제약)', 'AI 스마트 오버부킹 (StayOpt)',
            'AI + 고단가 보호 (검증분포)']
AI_POLICY = POLICIES[3]
YIELD_POLICY = POLICIES[4]
PROFIT = '시나리오 공헌이익 (원자료 금액단위)'
GAIN = '기준 대비 추정 이익차'

METHODOLOGY = '''관측값: 원자료의 예약, 취소 여부, ADR, 숙박일수. 추정값: 취소 확률과 정책별 재고·이익·Walk.
가정: 예약 1건=객실 1실, 객실 유형 통합, 입력 객실 수는 가상 용량, ADR 통화는 확정하지 않음.
2017-05-01 이후 접수·2017-08-31까지 도착 예약만 빈 재고에서 시작하는 폐쇄 코호트로 재생.
접수일=도착일-lead_time이며 같은 날 순서는 원자료 booking_id 순서. 기존 확정예약·거절 수요는 없음.
취소 시각은 의사결정에 사용하지 않으며 취소 객실의 중도 재판매도 없음. 추가 수요를 생성하지 않음.
예약별 독립 체크인 Bernoulli를 가정하고 한 예약의 체크인 여부는 연박 전체에 동일하게 적용.
모든 전략에 동일한 날짜별 P(잠재 체크인 객실수>용량) 상한 적용(정확한 Poisson-binomial 계산).
이 상한은 모델 가정하의 위험으로 실제 발생률 보장 또는 전체 기간 위험 상한이 아님.
결과 재생 시 접수 우선순위로 전체 숙박을 배정하고, 하루라도 수용 불가하면 전체 예약을 이관.
이관 비용=ADR×전체 숙박일수×비용배수, 호텔 투숙 매출은 0. 취소 수입·재판매·고정비·평판비는 미반영.
기대 이익은 전체 숙박 수용 실패의 union-bound를 이용한 보수적 하한이며 전역 최적해가 아닌 순차 휴리스틱.
가격 보호는 검증 코호트의 리드타임 구간별 ADR 60분위수를 사용하며 예측 점유율 80% 이상인 숙박일을 보호.
14일 미만 리드타임에는 잔여일수/14로 보호 가격을 낮춤. 연박의 보호 숙박일 기회비용을 합산.
기대 한계 공헌이익 하한이 기대 보호 비용보다 작은 요청을 거절하는 휴리스틱으로 최적 Bid-Price 해법이 아님.
가격 기준은 테스트 결과로 조정하지 않음. 가격 설정 미제공 시 다섯 번째 전략의 보호는 비활성.
원논문은 도착 하루 전 변경이력 추출을 설명함. ADR은 거래 기반, 보증금은 도착/취소 전 지급 기록으로 계산.
최초 예약 시점 모델로 검증됐다는 뜻이 아니며, 위험/가격/수익은 정보 시점 제한이 있는 회고적 시뮬레이션.
신규 단건·배치는 별도 명시 재고를 사용하고 원자료 최종 재고를 운영 재고로 사용하지 않음.
모델 입력의 최초 접수 시점 가용성을 보증할 수 없음. 실현 매출·인과적 개선액 아님.'''

@dataclass
class BacktestResult:
    summary_df: pd.DataFrame
    daily_df: pd.DataFrame
    monthly_df: pd.DataFrame
    capacity_per_day: int
    n_days: int
    metrics_by_policy: dict
    decisions_df: pd.DataFrame
    inventory_df: pd.DataFrame
    methodology: str = METHODOLOGY
    ai_nightly_pmfs: dict | None = None
    price_settings: dict | None = None
    policy_nightly_pmfs: dict | None = None


def _tail(pmf, capacity):
    return float(pmf[capacity + 1:].sum())


def run_newsvendor_overbooking_backtest(df_test, p_cancel_test, capacity_per_day,
        margin_rate=0.70, walk_cost_mult=2.0, max_walk_prob=0.15,
        n_mc_draws=300, random_state=42, price_protection: PriceProtection | None = None):
    """Deterministic closed-cohort, multi-night, sequential risk-constrained replay.

    Legacy MC arguments are accepted for compatibility; exact distributions replace MC.
    Decisions never access observed is_canceled; outcomes are evaluated only afterwards.
    """
    if (isinstance(capacity_per_day, bool) or int(capacity_per_day) != capacity_per_day
            or capacity_per_day < 1):
        raise ValueError('capacity_per_day must be a positive integer')
    if not (0 <= margin_rate <= 1 and walk_cost_mult >= 0 and 0 <= max_walk_prob <= 1):
        raise ValueError('Invalid margin/cost/risk settings')
    te = df_test.copy()
    probs = np.asarray(p_cancel_test, dtype=float)
    if len(te) == 0 or probs.shape != (len(te),) or not np.isfinite(probs).all() or ((probs < 0) | (probs > 1)).any():
        raise ValueError('Nonempty bookings and aligned finite probabilities in [0, 1] required')
    if te.booking_id.duplicated().any():
        raise ValueError('booking_id must be unique')
    if not te.is_canceled.isin([0, 1]).all() or not np.isfinite(te.adr).all() or (te.adr <= 0).any():
        raise ValueError('Invalid observed outcomes/ADR')
    if (te.total_nights <= 0).any() or (te.total_nights % 1 != 0).any():
        raise ValueError('Positive integer total_nights required')
    te['p_cancel'] = probs
    te['arrival_date'] = pd.to_datetime(te.arrival_date)
    te['booking_date'] = te.arrival_date - pd.to_timedelta(te.lead_time, unit='D')
    te['departure_date'] = te.arrival_date + pd.to_timedelta(te.total_nights, unit='D')
    te = te.sort_values(['booking_date', 'booking_id'], kind='stable').reset_index(drop=True)
    protection = price_protection or PriceProtection()
    if protection.fitted_until is not None and pd.Timestamp(protection.fitted_until) >= te.booking_date.min():
        raise ValueError('Price-protection validation must mature before the first test request')
    C = int(capacity_per_day)
    dates = pd.date_range(te.arrival_date.min(), te.departure_date.max() - pd.Timedelta(days=1))
    N = len(dates)
    spans = [(int((r.arrival_date-dates[0]).days), int((r.departure_date-dates[0]).days)) for r in te.itertuples()]
    decisions, inventory, metrics = [], [], {}
    ai_nightly_pmfs = {}
    policy_nightly_pmfs = {}
    for policy, ratio in zip(POLICIES, [1.0, 1.15, 1.30, None, None]):
        state=InventoryState.empty(dates[0],dates[-1],C)
        config=AdmissionConfig(margin_rate,walk_cost_mult,max_walk_prob,
            protection if policy==YIELD_POLICY else None,ratio)
        accepted=[]
        for j,row in enumerate(te.itertuples()):
            verdict=assess_booking(state,row.booking_id,row.arrival_date,row.total_nights,row.adr,
                row.p_cancel,row.lead_time,config,commit=True,details=False)
            decisions.append(dict(policy=policy,booking_id=row.booking_id,booking_date=row.booking_date,
                arrival_date=row.arrival_date,departure_date=row.departure_date,accepted=verdict['accepted'],
                proposed_max_nightly_risk=verdict['after_max_risk'],
                marginal_profit_lower_bound=verdict['marginal_profit_lower_bound'],
                expected_protection_cost=verdict['expected_protection_cost'],protected_nights=verdict['protected_nights'],
                conditional_minimum_adr=verdict['minimum_adr'],quote_status=verdict['quote_status'],reason=verdict['reason']))
            if verdict['accepted']:accepted.append(j)
        pmfs=[state.pmfs[d] for d in dates]
        booked=np.array([state.booked[d] for d in dates])
        policy_nightly_pmfs[policy]={d:state.pmfs[d].copy() for d in dates}
        # Observed outcomes are accessed ONLY here. No releases/refilling using labels.
        occupied = np.zeros(N, dtype=int)
        potential = np.zeros(N, dtype=int)
        revenue, cost = np.zeros(N), np.zeros(N)
        walk_nights, walk_starts = np.zeros(N, dtype=int), np.zeros(N, dtype=int)
        walks = shows = 0
        for j in accepted:
            row = te.iloc[j]
            if row.is_canceled:
                continue
            shows += 1
            start, end = spans[j]
            potential[start:end] += 1
            if np.any(occupied[start:end] >= C):
                walks += 1
                walk_starts[start] += 1
                walk_nights[start:end] += 1
                cost[start:end] += row.adr * walk_cost_mult
            else:
                occupied[start:end] += 1
                revenue[start:end] += row.adr * margin_rate
        risk = np.array([_tail(pmf, C) for pmf in pmfs])
        assert np.all(occupied <= C)
        assert risk.max() <= max_walk_prob + 1e-10
        profit = revenue-cost
        metrics[policy] = dict(rev=float(profit.sum()), walks=walks,
            empty=int((C-occupied).sum()), accepted=len(accepted), shows=shows,
            walk_days=int((walk_starts > 0).sum()), walk_nights=int(walk_nights.sum()),
            max_predicted_risk=float(risk.max()))
        metrics[policy]['price_rejections'] = sum(r['policy']==policy and r['reason']=='price_protection' for r in decisions)
        metrics[policy]['accepted_weighted_adr'] = float(te.iloc[accepted].eval('adr * total_nights').sum()/te.iloc[accepted].total_nights.sum()) if accepted else 0.
        if policy == AI_POLICY:
            ai_nightly_pmfs = {dates[d]: pmfs[d].copy() for d in range(N)}
        inventory.append(pd.DataFrame(dict(policy=policy, date=dates, booked_room_nights=booked,
            predicted_occupancy=[sum(i*p for i,p in enumerate(pmf)) for pmf in pmfs],
            predicted_overflow_prob=risk, replay_potential_occupancy=potential,
            replay_occupied=occupied, replay_empty=C-occupied, replay_walk_starts=walk_starts,
            replay_walk_room_nights=walk_nights, scenario_contribution=profit)))
    inv = pd.concat(inventory, ignore_index=True)
    base = metrics[POLICIES[0]]['rev']
    summary = []
    for policy, m in metrics.items():
        summary.append({'정책': policy, PROFIT: m['rev'], GAIN: m['rev']-base,
            '추정 이익차(%)': (m['rev']-base)/base*100 if base else np.nan,
            '재생 Walk 예약(건)': m['walks'], '재생 Walk 객실박': m['walk_nights'],
            '재생 Walk 발생일': m['walk_days'], '재생 빈 객실박': m['empty'],
            '재생 점유율(%)': 100*(1-m['empty']/(C*N)),
            '최대 예측 일별 초과확률(%)': 100*m['max_predicted_risk'],
            '재생 Walk 발생일 비율(%)': 100*m['walk_days']/N,
            '공통 위험상한(%)': max_walk_prob*100, '접수 예약(건)': m['accepted'],
            '가격 보호 거절(건)': m['price_rejections'], '접수 객실박 가중 ADR': m['accepted_weighted_adr']})
    daily = pd.DataFrame({'date': dates})
    for policy, prefix in [(POLICIES[0], 'base'), (AI_POLICY, 'ai'), (YIELD_POLICY, 'yield')]:
        frame = inv[inv.policy == policy].reset_index(drop=True)
        daily[f'{prefix}_profit'] = frame.scenario_contribution
        daily[f'{prefix}_occupied'] = frame.replay_occupied
        daily[f'{prefix}_risk'] = frame.predicted_overflow_prob
    daily['gain'] = daily.ai_profit-daily.base_profit
    daily['cumulative_base'] = daily.base_profit.cumsum()
    daily['cumulative_ai'] = daily.ai_profit.cumsum()
    daily['month'] = daily.date.dt.strftime('%Y-%m')
    monthly = daily.groupby('month', as_index=False).agg(
        base_profit=('base_profit', 'sum'), ai_profit=('ai_profit', 'sum'), gain=('gain', 'sum'))
    monthly.columns = ['월', '기준 추정 공헌이익', 'AI 추정 공헌이익', '추정 이익차']
    return BacktestResult(pd.DataFrame(summary), daily, monthly, C, N, metrics,
                          pd.DataFrame(decisions), inv, ai_nightly_pmfs=ai_nightly_pmfs,
                          price_settings=protection.as_dict(),policy_nightly_pmfs=policy_nightly_pmfs)


def evaluate_incremental_booking(
    bt: BacktestResult,
    arrival_date: pd.Timestamp,
    total_nights: int,
    adr: float,
    p_cancel: float,
    margin_rate: float,
    walk_cost_mult: float,
    max_walk_prob: float,
) -> dict:
    """Legacy retrospective wrapper, now using the same engine and known horizon."""
    return assess_booking(inventory_from_backtest(bt,AI_POLICY),'single-preview',arrival_date,total_nights,
        adr,p_cancel,0,AdmissionConfig(margin_rate,walk_cost_mult,max_walk_prob))


def inventory_from_backtest(bt,policy=AI_POLICY):
    pmfs=(bt.policy_nightly_pmfs or {}).get(policy,bt.ai_nightly_pmfs if policy==AI_POLICY else None)
    if not pmfs:raise ValueError('No stored distribution for selected policy')
    frame=bt.inventory_df[bt.inventory_df.policy==policy]
    return InventoryState({d:bt.capacity_per_day for d in frame.date},
        {d:p.copy() for d,p in pmfs.items()},dict(zip(frame.date,frame.booked_room_nights)),
        label='retrospective final portfolio; NOT a live inventory snapshot')


def compute_risk_frontier(
    df_test: pd.DataFrame,
    p_cancel_test: np.ndarray,
    capacity_per_day: int,
    margin_rate: float = 0.70,
    walk_cost_mult: float = 2.0,
    risk_grid: tuple[float, ...] = (0.0, 0.02, 0.05, 0.10, 0.15, 0.25),
    price_protection: PriceProtection | None = None,
) -> pd.DataFrame:
    """Evaluate StayOpt AI profit, occupancy, and Walk counts across risk-cap levels."""
    rows = []
    for r in risk_grid:
        res = run_newsvendor_overbooking_backtest(
            df_test=df_test,
            p_cancel_test=p_cancel_test,
            capacity_per_day=capacity_per_day,
            margin_rate=margin_rate,
            walk_cost_mult=walk_cost_mult,
            max_walk_prob=float(r),
            price_protection=price_protection,
        )
        base = res.metrics_by_policy[POLICIES[0]]
        ai = res.metrics_by_policy[AI_POLICY]
        protected=res.metrics_by_policy[YIELD_POLICY]
        occ_pct = 100.0 * (1.0 - ai['empty'] / (res.capacity_per_day * res.n_days))
        rows.append({
            '위험 상한(%)': round(r * 100.0, 1),
            'AI 추정 공헌이익': round(ai['rev'], 1),
            '기준 대비 이익차': round(ai['rev'] - base['rev'], 1),
            '재생 Walk 예약(건)': int(ai['walks']),
            '재생 점유율(%)': round(occ_pct, 1),
            '가격 보호 추정 공헌이익': protected['rev'],
            '가격 보호 Walk 예약(건)': protected['walks'],
            '가격 보호 이익차': protected['rev']-ai['rev'],
        })
    return pd.DataFrame(rows)
