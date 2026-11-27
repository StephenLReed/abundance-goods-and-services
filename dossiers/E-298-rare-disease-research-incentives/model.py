"""Replay sponsor outlays, compute capacity, comparative planning and contract cash."""

from csv import DictReader
from math import sqrt
from pathlib import Path
from statistics import NormalDist
import sys

import engineering as e

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START, CUTOFF, YEARS, DISCOUNT = 2027, 2036, 10, .12
CASES = (("base", "base", .16, .90, 1.12, 1, False),
         ("central", "central", .11, 1, 1, 1, False),
         ("high_adjacent", "high", .08, 1, .97, 1, False),
         ("buyer_delay", "central", .17, .94, 1.12, .63, False),
         ("late_automation", "central", .11, 1, 1.045, 1, True),
         ("high_late_automation", "high", .08, 1, 1.035, 1, True))


def decode(key, value):
    if key in {"offer", "unit", "case"}:
        return value
    if "|" in value:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def load(name):
    with (HERE / name).open(newline="") as source:
        return [{key: decode(key, val) for key, val in row.items()} for row in DictReader(source)]


def market(offers):
    for p in offers:
        us, ex, fee = (p[key] for key in ("us_buyers", "export_buyers", "annual_us_fee"))
        yield dict(offer=p["offer"], unit=p["unit"], assumed_us_buyers=us, assumed_global_buyers=us+ex,
                   us_tam=us*fee, global_tam=round((us+ex*p["export_price_fraction"])*fee))


def commercial(offers):
    for p in offers:
        first = p["opening_year"]
        term = dict(first_year=first, operating_years=YEARS, discount_rate=DISCOUNT,
                    working_capital_fraction_of_revenue=.07)
        for name, path, churn, price, cost, conversion, late in CASES:
            counts = p[f"{path}_us"][first-START:]
            counts += [round(counts[-1]*1.06**i) for i in range(1, YEARS-len(counts)+1)]
            offer = {**p, "central_us_new": counts, "us_sam": p["us_buyers"], "export_sam": p["export_buyers"],
                     "fixed_opex_annual_growth": .025}
            case = dict(churn=churn, price_multiplier=price, cost_multiplier=cost, new_account_multiplier=conversion)
            us, ex = plan_account_sales(offer, case, YEARS)
            if late:
                retained = 1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0, 2033-first), YEARS):
                    us[i], ex[i] = round(us[i]*retained), round(ex[i]*retained)
            for results in simulate(term, offer, case, us, ex):
                yield {"offer": p["offer"], "case": name, **results}


def scoring_simulation(cases):
    z = NormalDist().inv_cdf(.95)
    for p in cases:
        n = (p["original_2034"]+p["original_2035"])//2
        control, treated = p["otherwise_funded_rate"], p["programme_rate"]
        gain = treated-control
        lower = gain-z*sqrt(p["broad_design_effect"]*(control*(1-control)+treated*(1-treated))/n)
        compute_first, compute_deferred = p["compute_first_rate"], p["compute_deferred_rate"]
        effect = compute_first-compute_deferred
        exposed = round(n*p["bottleneck_share_treatment"])
        # Planning approximation assumes the nested stratum has equal early and deferred halves.
        lower_compute = effect-z*sqrt(p["broad_design_effect"]*(compute_first*(1-compute_first)
                                                               + compute_deferred*(1-compute_deferred))/exposed)
        broad_gate = gain+1e-12 >= .10 and gain/control+1e-12 >= .30 and lower > 0
        share = max(0, effect)*exposed/(gain*n) if gain > 0 else 0
        signed = round(sum(p[f"eligible_m_{year}"] for year in (2034, 2035, 2036)), 6)
        dual_years = sum(bool(p[f"eligible_m_{year}"] and p[f"usable_awards_{year}"]) for year in (2034, 2035, 2036))
        usable = sum(p[f"usable_awards_{year}"] for year in (2034, 2035, 2036))
        resource_gate = signed >= 10 and dual_years >= 2 and usable >= 25
        programme_gate = (n*2 >= 100 and p["diagnoses"] >= 10 and p["institutes"] >= 10
                          and resource_gate and broad_gate and share >= .25 and lower_compute > 0)
        yield dict(case=p["case"], original_per_arm=n, diagnoses=p["diagnoses"], institutes=p["institutes"],
                   additional_starts=round(gain*n, 2), gain_points=round(100*gain, 2), relative_gain=round(gain/control, 4),
                   broad_lower_points=round(100*lower, 2), compute_effect_points=round(100*effect, 2),
                   compute_lower_points=round(100*lower_compute, 2), point_attributable_share=round(share, 4),
                   assigned_exposed_on_broad_scale=exposed, qualified_resource_years=dual_years,
                   signed_funding_m=signed, unique_usable_awards_target=usable, resource_numeric_target=resource_gate,
                   broad_effect_numeric_target=broad_gate, main_design_numeric_target=programme_gate,
                   exact_board_assumed_target=bool(programme_gate and p["exact_board_target"]))


def programme(cases):
    for p in cases:
        opening = p["opening"]
        cash = pv = peak = 0
        for year in range(START, opening+YEARS):
            age = max(0, year-opening+1)
            intake = p.get(f"original_{year}", 0)
            qualifying = round(1_000_000*p.get(f"eligible_m_{year}", 0))
            awards = p.get(f"usable_awards_{year}", 0)
            # Awards after 2036 are modeled service, outside the scored population.
            successor = year > CUTOFF
            support = qualifying
            if successor:
                awards = round(p["usable_awards_2035"]*.8)
                support = round(p["eligible_m_2035"]*1_000_000*.85)
                intake = round(p["original_2035"]*.85)
            if opening <= year < 2034:
                intake = round(age*p["original_2034"]*.11)
                awards = round(age*p["usable_awards_2034"]*.08)
                support = round(age*p["eligible_m_2034"]*100_000)
            prep = round(p["preparation"]/(opening-START)) if year < opening else 0
            core = p["annual_core"] if age else 0
            admin = round(intake*p["per_intake"]*(.93 if year >= p["qualified_automation_year"] else 1))
            hours = awards*p["normalized_hours_per_award"]
            used_capacity = round(hours*p["normalized_hour_cash"])
            service = awards*p["cash_per_usable_award"]
            committed_capacity = round(used_capacity*.22)
            cost = prep + core + admin + support + used_capacity + committed_capacity + service
            public = round(cost*p["public_fraction"])
            partner = round(cost*p["partner_fraction"])
            gap = cost-public-partner
            cash -= gap
            peak = max(peak, -cash)
            pv -= gap/(1+DISCOUNT)**(year-START)
            yield dict(case=p["case"], year=year, operating_year=age, assessed_proposals=intake,
                       original_scored_intake=p.get(f"original_{year}", 0), qualified_awards_target_in_use=awards,
                       normalized_hours_in_use=hours, qualifying_signed_support=qualifying, sponsor_support_path=support,
                       start_up_investment=prep, fixed_opex=core, intake_review_cash=admin, capacity_reservation_cash=committed_capacity,
                       measured_usage_cash=used_capacity, onboarding_and_research_support=service, expense=cost,
                       planned_public_funding=public, planned_partner_funding=partner, residual_cash_requirement=gap,
                       cumulative_uncovered=peak, discounted_uncovered=round(-pv))


def main():
    offers = load("offers.csv")
    cases = load("programme.csv")
    trade = list(commercial(offers))
    funds = list(programme(cases))
    tables = dict(markets=list(market(offers)), commercial_cash=trade,
                  commercial_2036=[r for r in trade if r["calendar_year"] == CUTOFF],
                  commercial_year_10=[r for r in trade if r["operating_year"] == YEARS],
                  programme_cash=funds, programme_2036=[r for r in funds if r["year"] == CUTOFF],
                  programme_year_10=[r for r in funds if r["operating_year"] == YEARS],
                  scoring_plan=list(scoring_simulation(cases)), comparison_sensitivity=list(e.comparison()),
                  independent_compute_sensitivity=list(e.compute_attribution()), subgroup_planning_power=list(e.power_sensitivity()), approved_forecast=list(e.original_forecast()))
    for key, rows in tables.items():
        write_rows(HERE / "projections" / (key+".csv"), rows)


if __name__ == "__main__":
    main()
