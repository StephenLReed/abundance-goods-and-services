"""Reproduce the fixed contract, price-vintage and cash denominator gates."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import accumulate
from math import inf, isfinite
from random import Random
from statistics import mean


MONTHS = tuple(f"{2031+(month+9)//12}-{(month+9)%12+1:02}" for month in range(60))
INITIAL = slice(0,12)
FINAL = slice(48,60)


def inherited(spec):
    result = {}
    for name, details in spec.items():
        result[name] = {**result.get(details.get("inherit"), {}), **details}
    return result


@dataclass(frozen=True)
class Loan:
    origination_year: int
    payment_cents: int
    end_month: int = 60
    change_month: int | None = None
    reversion_month: int | None = None
    is_fixed: bool = True
    change_cents: int = 9700

    def payment_in_month(self, month):
        if month >= self.end_month:
            return 0
        changed = self.change_month is not None and month >= self.change_month
        if changed and (self.reversion_month is None or month < self.reversion_month):
            return self.payment_cents + self.change_cents
        return self.payment_cents


def classify_portfolio(loans):
    original = [
        note for note in loans if note.is_fixed and note.origination_year<2027
        and note.payment_in_month(0)>0
    ]
    baseline = sum(note.payment_cents for note in original)
    same = [
        note for note in original if note.end_month >= len(MONTHS)
        and (note.change_month is None or note.change_month >= len(MONTHS))
    ]
    retained = sum(note.payment_cents for note in same)
    return len(original), len(same), baseline, retained


@dataclass(frozen=True)
class Household:
    weight: float
    annual_cash: float
    annual_essentials_and_escrow: float
    annual_other_debt: float
    collateral: float
    underlying_ltv: float
    loan_sizes: tuple
    transition_rank: float
    income_noise: float
    delinquency_rank: float
    loss_rank: float
    loan_link_rank: float
    cash_link_rank: float
    bridge_rank: float


def sample(settings):
    rng = Random(751033)
    n = settings["fixture_households"]
    weights = [rng.uniform(.62,1.4) for _ in range(n)]
    scale = settings["original_households"]/sum(weights)
    for w in weights:
        cash = rng.choices((0,36400,53500,76500,111000,165000,220000),(.007,.10,.17,.27,.24,.155,.058))[0]
        cash *= rng.uniform(.80,1.21)
        payment = round((cash*rng.uniform(.115,.275)+4600)/12*100)
        essentials = 19600 + rng.uniform(.23,.48)*cash + rng.uniform(0,7300)
        other_debt = rng.uniform(.01,.09)*cash
        loan_sizes = (payment,round(payment*rng.uniform(.12,.33)))
        yield Household(
            w*scale,cash,essentials,other_debt,rng.uniform(128000,710000),rng.uniform(.20,.95),
            loan_sizes,rng.random(),rng.gauss(0,.102),rng.random(),rng.random(),rng.random(),rng.random(),rng.random()
        )


def median(values):
    """Weighted lower median, allowing explicit infinite bound values."""
    if not values:
        return None
    threshold = sum(w for _, w in values)/2
    ordered = sorted(values)
    for (value, _), running in zip(ordered, accumulate(w for _, w in ordered), strict=True):
        if running>=threshold-1e-6:
            return value
    return ordered[-1][0]


def change(payment0, payment1, cash0, cash1):
    if cash0<=0:
        return None
    if cash1<=0:
        return inf
    return (payment1/cash1)/(payment0/cash0)-1


def display(value):
    if value is None:
        return ""
    if isfinite(value):
        return round(value,7)
    return "+inf" if value>0 else "-inf"


def cpi(name, case):
    rows = []
    for n, month in enumerate(MONTHS):
        missing = month==case.get("missing_month")
        restored = missing and case.get("official_reconstruction",False)
        raw = 310*case["cpi_ratio"]**(n/48)
        value = round(raw,9) if not missing or restored else None
        rows.append({
            "case":name,"month":month,"all_items_cpi_u":value,"origin_status":"official_reconstruction" if restored
            else "missing" if missing else "file_observation","vintage":"2038-09-30-synthetic",
            "core_goods_index":round(310*case["core_goods_ratio"]**(n/48),9),
        })
    base, end = rows[INITIAL], rows[FINAL]
    base_by_month = {r["month"][-2:]: r["all_items_cpi_u"] for r in base}
    end_by_month = {r["month"][-2:]: r["all_items_cpi_u"] for r in end}
    same_months = [m for m in base_by_month if base_by_month[m] is not None and end_by_month[m] is not None]
    matched_ratio = mean(end_by_month[m] for m in same_months)/mean(base_by_month[m] for m in same_months)
    official = matched_ratio if len(same_months)==12 else None
    core = mean(r["core_goods_index"] for r in end)/mean(r["core_goods_index"] for r in base)
    return rows, official, matched_ratio, core, len(same_months)


def contract_transition(hh, case, probabilities):
    # Each case uses the same household ranks; lower income is modestly associated with exit.
    severity = case.get("attrition_scale",1.0)
    rank = hh.transition_rank + .19 * min(hh.income_noise,0)
    accumulated = 0
    state = "unchanged"
    for name, value in probabilities.items():
        accumulated += value*severity
        if rank < accumulated:
            state = name
            break
    first = Loan(2023, hh.loan_sizes[0])
    second = Loan(2025, hh.loan_sizes[1]) if hh.loss_rank < .32 or state=="second_contract_changes" else None
    event_month = 12+int(hh.loss_rank*45)
    if state=="temporary_terms_change":
        first = Loan(2023, first.payment_cents, change_month=event_month, reversion_month=event_month+1)
    elif state=="second_contract_changes":
        second = Loan(2025, second.payment_cents, end_month=event_month)
    elif state=="modify":
        first = Loan(2023, first.payment_cents, change_month=event_month)
    elif state!="unchanged":
        first = Loan(2023, first.payment_cents, end_month=event_month)
        if second is not None:
            second = Loan(2025, second.payment_cents, end_month=event_month)
    loans = (first, second) if second is not None else (first,)
    return state, classify_portfolio(loans)


def debt_gate(name, case, config, population):
    months, ratio, common, core, common_count = cpi(name,case)
    transition_weights = defaultdict(float)
    official_cash, split_cash = [], []
    known = potential = missing_cash = starting_cash_nonpositive = 0
    weighted_delinquent = negative_equity = negative_margin = paid_total = scheduled_total = 0
    bridge_offer = bridge_paid = absent_start_coverage = partial = 0
    linked_no_cash_in_original_frame = linked_no_cash_in_continuers = 0
    for hh in population:
        weight = hh.weight
        state, (n, same, baseline_cents, retained_cents) = contract_transition(hh,case,config["transition_probabilities"])
        observed_contract = hh.loan_link_rank >= case.get("contract_unknown_rate",.018)
        transition_weights[state if observed_contract else "unknown_contract_history"] += weight
        payment = 12*baseline_cents/100
        net_income1 = hh.annual_cash*(1+case["income_change"]+hh.income_noise)
        if hh.loss_rank < (.021 if case["income_change"]<0 else .009) and hh.annual_cash>0:
            net_income1 = 0
        end_private_cost = hh.annual_essentials_and_escrow*case["essentials_ratio"]+hh.annual_other_debt
        needs_help = (0<hh.annual_cash<config["bridge"]["max_baseline_cash"] and
                      net_income1 < payment+end_private_cost and hh.annual_cash >= payment)
        granted = (case.get("bridge_active",False) and state=="unchanged" and observed_contract
                   and hh.loan_link_rank>=1-config["bridge"]["capacity"]
                   and needs_help and hh.bridge_rank<config["bridge"]["takeup"])
        if granted:
            net_income1 += config["bridge"]["per_month"]*config["bridge"]["months"]
            bridge_paid += weight
        if observed_contract and state=="unchanged" and needs_help:
            bridge_offer += weight

        if not observed_contract:
            potential += weight
            continue
        if n==0:
            absent_start_coverage += weight
            continue
        cash_linked = hh.cash_link_rank >= case.get("cash_unknown_rate",.035)
        cash_exhausted = cash_linked and hh.annual_cash>0 and net_income1<=0
        if cash_exhausted:
            linked_no_cash_in_original_frame += weight
        if 0 < same < n:
            partial += weight
            if cash_linked and hh.annual_cash>0:
                retained_payment = retained_cents*12/100
                split_cash.append((change(retained_payment,retained_payment,hh.annual_cash,net_income1),weight))
        if same!=n:
            continue
        known += weight
        if cash_exhausted:
            linked_no_cash_in_continuers += weight
        payable = 1 if hh.delinquency_rank > (.11 if net_income1<payment+end_private_cost else .027) else .73
        paid_total += payment*payable*weight
        scheduled_total += payment*weight
        weighted_delinquent += weight*(payable<1)
        negative_equity += weight*(hh.collateral*hh.underlying_ltv*.89 > hh.collateral*case["collateral_ratio"])
        negative_margin += weight*(net_income1 < payment+end_private_cost)
        if not cash_linked:
            missing_cash += weight
        elif hh.annual_cash<=0:
            starting_cash_nonpositive += weight
        else:
            official_cash.append((change(payment,payment,hh.annual_cash,net_income1),weight))

    floor = config["cohort_floor"]
    known_plus = known+potential
    cohort = "passes" if known>=floor else "below" if known_plus<floor else "unresolved"
    any_missing = missing_cash+potential
    low = median([*official_cash,(-inf,any_missing)]) if any_missing>0 else median(official_cash)
    high = median([*official_cash,(inf,any_missing)]) if any_missing>0 else median(official_cash)
    med = median(official_cash)
    share = config["cash_gate"]
    cash = "unresolved" if low is None or high is None or low<share<=high else "passes" if low>=share else "below"
    deep = "unresolved" if ratio is None else "passes" if ratio<=config["cpi_ceiling"]+1e-10 else "below"
    if "below" in (deep,cohort):
        real = "below"
    elif deep==cohort=="passes":
        real = "passes"
    else:
        real = "unresolved"

    if real==cash=="passes":
        event = "broad_deflation_and_median_cash_pressure"
    elif real=="passes":
        event = "real_payment_only" if cash=="below" else "real_payment_pass_cash_unresolved"
    elif real=="unresolved":
        event = "unresolved_real_payment"
    elif ratio is not None and ratio>=1 and cohort=="passes" and cash=="passes":
        event = "cash_pressure_with_nonnegative_cpi"
    elif ratio is not None and ratio>=1 and core<=.95 and cohort=="passes" and cash=="below":
        event = "selective_core_goods"
    else:
        event = "remaining"
    result = {
        "case":name,"comparable_month_pairs":common_count,"full_period_cpi_ratio":display(ratio),
        "common_month_cpi_ratio":display(common),"core_goods_ratio":display(core),
        "real_payment_change":display(1/ratio-1) if ratio is not None else "",
        "original_households":round(config["original_households"]),
        "confirmed_unchanged_households":round(known),"possible_unchanged_households":round(known_plus),
        "observed_mixed_portfolio_households":round(partial),"baseline_contract_ineligible":round(absent_start_coverage),
        "unjoined_cash_in_confirmed_continuers":round(missing_cash),
        "observed_starting_cash_nonpositive":round(starting_cash_nonpositive),
        "observed_original_positive_to_nonpositive_cash":round(linked_no_cash_in_original_frame),
        "observed_continuing_positive_to_nonpositive_cash":round(linked_no_cash_in_continuers),
        "linked_cash_median_change":display(med),"cash_change_lower_bound":display(low),"cash_change_upper_bound":display(high),
        "mixed_portfolios_retained_debt_linked_median":display(median(split_cash)),
        "scheduled_cash_paid_ratio":display(paid_total/scheduled_total) if scheduled_total else "",
        "delinquent_continuers":round(weighted_delinquent),"negative_equity_continuers":round(negative_equity),
        "negative_budget_margin_continuers":round(negative_margin),
        "modeled_bridge_eligible":round(bridge_offer),"modeled_bridge_paid":round(bridge_paid),
        "cohort_gate":cohort,"real_payment_gate":real,"cash_pressure_gate":cash,"result":event,
    }
    totals = [{"case":name,"transition":k,"households_original_frame":round(v)} for k,v in sorted(transition_weights.items())]
    return result, months, totals


def amortize(balance, apr, years, elapsed_months):
    monthly = apr/12
    pmt = balance*monthly/(1-(1+monthly)**(-years*12)) if monthly else balance/(years*12)
    for _ in range(elapsed_months):
        balance = max(0,balance*(1+monthly)-pmt)
    return pmt,balance


def examples():
    for years, p in ((24,.90),(10,.90),(24,.88),(24,1.08)):
        payment,balance=amortize(240000,.04,years,48)
        yield {"remaining_years_at_start":years,"cpi_ratio":p,"payment_monthly":round(payment,2),
               "nominal_balance_after_48_months": round(balance,2),"real_balance_after_48_months":round(balance/p,2),
               "real_payment_change":round(1/p-1,7)}
