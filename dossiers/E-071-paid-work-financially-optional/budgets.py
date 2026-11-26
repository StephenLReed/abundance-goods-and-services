"""Original-month household budgets and bounded take-up on a synthetic fixed population."""

from dataclasses import dataclass
from itertools import repeat
from math import floor
from random import Random
from statistics import mean

MONTHS = tuple(f"{year}-{month:02}" for year, start, end in ((2034,10,12),(2035,1,12),(2036,1,9))
               for month in range(start,end+1))


def inherited(spec):
    state = {}
    for name, details in spec.items():
        state[name] = {**state.get(details.get("inherit"), {}), **details}
    return state


@dataclass(frozen=True)
class Household:
    num: int
    region: str
    tenure: str
    all_adults_working_age: bool
    annual_spm_core: int
    outside_annual_needs: int
    stable_annual_nonlabor_net: int
    accessible_financial_assets: int
    delivery_rank: float
    service_rank: float
    evidence_rank: float
    employment_option: bool


def population(params):
    rng = Random(71583)
    regions = list(params["regional_spm_2025"])
    tenures = list(next(iter(params["regional_spm_2025"].values())))
    for i in range(params["synthetic_households"]):
        region = rng.choices(regions, (.24,.51,.25))[0]
        tenure = rng.choices(tenures, (.39,.25,.36))[0]
        composition = rng.choices((.52,.71,.88,1.0,1.2), (.27,.23,.18,.24,.08))[0]
        local_core = params["regional_spm_2025"][region][tenure] * composition * params["source_2025_to_model_2026"]
        assets = rng.choices((2000,17000,54000,155000,345000,720000,1360000), (.25,.22,.20,.15,.08,.06,.04))[0]
        regular = rng.choices((0,4000,10000,28000,42000), (.69,.12,.105,.046,.039))[0]
        yield Household(
            i+1, region, tenure, rng.random() < .87, round(local_core*rng.uniform(.92,1.08)),
            round(1600+2050*composition+rng.uniform(0,2600)), round(regular*rng.uniform(.83,1.16)),
            round(assets*rng.uniform(.58,1.32)), rng.random(), rng.random(), rng.random(), rng.random()<.63
        )


def solve(needs, incoming, start_assets, rate, *, extra_cash=0):
    reserve = sum(needs[-3:])
    regular = 0
    assets = start_assets
    allowance = withdrawn = 0
    first_year_draw = 0
    failure_month = ""
    first_shortage = 0
    for i,(due, received) in enumerate(zip(needs, incoming, strict=True)):
        if i in (0,12):
            allowance = max(0, (assets-reserve)*rate)
        regular += received+extra_cash-due
        if regular >= 0:
            continue
        need = -regular
        take = min(need, allowance)
        assets -= take
        allowance -= take
        withdrawn += take
        if i < 12:
            first_year_draw += take
        regular += take
        if regular < -.000001:
            first_shortage = -regular
            failure_month = MONTHS[i]
            break
    successful = not failure_month and assets+regular>=reserve-.000001
    return successful, reserve, first_year_draw, withdrawn, failure_month, first_shortage, round(assets+regular,2)


def monthflows(hh, plan, income, enabled=True):
    core = hh.annual_spm_core*(1-plan["market_relief"])
    extra_shelter = core*plan.get("shelter_share_of_core",0)*plan.get("shelter_expense_shock",0)
    gross = core+extra_shelter
    useful_services = core*plan["in_kind_relief"] if hh.service_rank<plan["in_kind_rate"] else 0
    monthly_cost = (gross+hh.outside_annual_needs-useful_services)/12
    needs = tuple(monthly_cost*(1.05 if i%12 in (2,3) else .99) for i in range(24))
    cash = tuple((hh.stable_annual_nonlabor_net + (income if enabled and i>=plan.get("wait_months",0) else 0))/12 for i in range(24))
    return needs,cash,useful_services


def eligible_for_transfer(hh, plan):
    if "eligibility_caps" not in plan:
        return True
    asset_cap, receipt_cap = plan["eligibility_caps"]
    return hh.accessible_financial_assets<=asset_cap and hh.stable_annual_nonlabor_net<receipt_cap


def metric(hh, plan, cash):
    needs,incoming,_ = monthflows(hh,plan,cash,hh.delivery_rank<plan["reach"] and eligible_for_transfer(hh,plan))
    accessible = hh.accessible_financial_assets*(1-plan.get("asset_haircut",0))
    return solve(needs,incoming,accessible,.03)[0]


def backsolve(people, plan):
    low, high = 0,60000
    round_to = 250
    while high-low>round_to:
        midpoint = ((high+low)//(2*round_to))*round_to
        rate = mean(metric(h,plan,midpoint) for h in people)
        if rate>=plan["target_share"]:
            high = midpoint
        else:
            low = midpoint
    return high


def score(params):
    people = list(population(params))
    cases = inherited(params["scenarios"])
    high_cash = backsolve(people,cases["depicted_high"])
    summary, strata = [], []
    for name, spec in cases.items():
        case = dict(spec)
        cash = high_cash if "target_share" in case else case["cash"]
        flags = []
        support_cost, enrolled, supported_services = 0,0,0
        for h in people:
            target = eligible_for_transfer(h,case)
            enrolled_here = target and h.delivery_rank<case["reach"]
            needs, income, service = monthflows(h,case,cash,enrolled_here)
            assets = h.accessible_financial_assets*(1-case.get("asset_haircut",0))
            rate2, main, rate4, full = (solve(needs,income,assets,r)[0] for r in (.02,.03,.04,1))
            part = main or (h.employment_option and solve(needs,income,assets,.03,extra_cash=1000)[0])
            baseline = solve(needs,tuple(repeat(h.stable_annual_nonlabor_net/12,24)),assets,.03)[0]
            without_gap, with_all_cash, _ = monthflows(h,case,cash,True)
            possible_by_cash = target and not baseline and solve(without_gap,with_all_cash,assets,.03)[0]
            evidence = h.evidence_rank >= case.get("missing_evidence_rate",0)
            flags.append((h,main,rate2,rate4,full,part,baseline,possible_by_cash,target,evidence))
            support_cost += service
            supported_services += service>0
            enrolled += enrolled_here
        n = len(people)
        baseline_already = sum(v[6] for v in flags)
        cross = sum(v[7] for v in flags)
        eligible = sum(v[8] for v in flags)
        low = sum(v[1] and v[9] for v in flags)/n
        up = sum(v[1] or not v[9] for v in flags)/n
        main = mean(v[1] for v in flags)
        for field, kinds in (
            ("tenure",{v[0].tenure for v in flags}),("region",{v[0].region for v in flags}),
            ("all_adults_working_age",{True}),
        ):
            for kind in sorted(kinds):
                group = [v for v in flags if getattr(v[0],field)==kind]
                strata.append({
                    "case":name,"dimension":field,"stratum":kind,"synthetic_households":len(group),
                    "model_durable_share":round(mean(v[1] for v in group),7),
                    "confirmed_if_missing":round(mean(v[1] and v[9] for v in group),7),
                })
        summary.append({
            "case":name,"synthetic_households":n,"net_annual_increment_per_paid_household_2026":cash,
            "delivered_cash_share":round(enrolled/n,7),"service_access_share":round(supported_services/n,7),
            "equivalent_service_relief_across_all_households_2026":round(support_cost/n,2),
            "durable_2pct":round(mean(v[2] for v in flags),7),"durable_3pct":round(main,7),
            "durable_4pct":round(mean(v[3] for v in flags),7),
            "liquid_runway_share":round(mean(v[4] for v in flags),7),
            "part_time_or_no_work_share":round(mean(v[5] for v in flags),7),
            "evidence_lower":round(low,7),"evidence_upper":round(up,7),
            "same_eligible_cash_assignment_lower":round((baseline_already+max(0,enrolled+cross-eligible))/n,7),
            "same_eligible_cash_assignment_upper":round((baseline_already+min(enrolled,cross))/n,7),
            "outcome_at_twenty_percent":"passes" if low>=.2 else "unresolved" if up>=.2 else "below",
        })
    return summary,strata


def fixtures():
    entries = (
        ("reserve_built_from_surplus",0,[3400]*24),
        ("minimum_recomputed_draw",1037500,[0]*24),
        ("slightly_below_recomputed_draw",1037499,[0]*24),
        ("first_year_cap_looks_sufficient",1007500,[0]*24),
        ("support_arrives_too_late",5000,[0]*3+[2700]*21),
        ("expiring_help",90000,[2500]*11+[1500]*13),
        ("sustainable_at_zero_earnings",30000,[2500]*24),
    )
    for label, assets, cash in entries:
        result = solve([2500]*24,cash,assets,.03)
        eligible, reserve, year1, total, month, amount, close = result
        yield {
            "case":label,"starting_accessible_assets":assets,"reserve_required":reserve,"year_one_draw":round(year1,2),
            "total_draw":round(total,2),"earliest_observed_budget_gap":month,"gap_when_first_failing":round(amount,4),
            "cash_and_accessible_assets_at_stop":close,"durable":eligible
        }
