"""Replay E-044 field evidence, population reach and paid delivery capacity."""

import csv
import json
import sys
from math import ceil, exp, prod
from pathlib import Path
from statistics import NormalDist

from field import authorization_examples, comparison_examples, fixtures, signal_and_error_examples
from reach import replay

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

CONF = json.loads((HERE / "assumptions.json").read_text())
START, TARGET = CONF["first_calendar_year"], CONF["target_year"]
ADULTS = CONF["u_s_adults_2036"]


def population(contacts):
    with (HERE / "census_main_series.csv").open() as f:
        deaths = sum(int(row["all_projected_deaths"]) for row in csv.DictReader(f))
    return round(ADULTS * (1 - exp(-deaths * contacts / ADULTS)))


def national(bereaved):
    for scenario, assumptions in CONF["national"].items():
        rate = prod(assumptions.values())
        yield {"scenario": scenario, "recently_bereaved_original_adults": bereaved, **assumptions,
               "verified_adoption_rate": round(rate, 9), "verified_unique_adults": round(rate * bereaved),
               "one_percent_original_adult_count": ceil(.01 * bereaved)}


def loss_sensitivity():
    for contacts in (3.3, 4.6, 5.8):
        bereaved = population(contacts)
        for r in national(bereaved):
            yield {"relevant_bereaved_adult_contacts_per_death": contacts, **r}


def sample_sizing():
    z = NormalDist().inv_cdf(.95)
    for point in (.011, .012, .015, .020):
        for effect in (1., 1.5, 2.):
            n = ceil(effect * z * z * point * (1 - point) / (point - .01) ** 2)
            yield {"point_among_recent_bereaved": point, "design_effect": effect, "fixed_use_floor": .01,
                   "approximately_usable_eligible_originals": n,
                   "adult_invites_if_25_percent_eligible_and_60_percent_effectively_observed": ceil(n / (.25 * .60))}


def source_forecasts():
    for label, lo, center, high in (
        ("exact_paid_field_event", 29.848, 58.7325, 82.99072),
        ("exact_and_express_lifetime_donor_permission", 8.05896, 28.778925, 64.732762),
        ("exact_and_newly_generated_distinctive_voice", 11.9392, 37.001475, 71.372019),
        ("exact_and_1_percent_recently_bereaved_population", 4.4772, 19.96905, 51.454246),
        ("recorded_archive_ordered_on_exact_absence", 57.52464, 38.79145, 16.703113),
        ("exact_share_of_ordered_availability", 34.161724, 60.223668, 83.245591),
    ):
        yield {"event": label, "source_restricted_percent": lo, "source_central_percent": center, "source_rapid_percent": high}


def commercialization(offer, case, kind, launch, requested):
    cur = [0, 0]
    new_us, new_export, capacity = [], [], []
    for j, demand in enumerate(zip(*requested)):
        year = START + j
        opened = year >= launch
        robotic = opened and year >= case["robotic_ready"]
        keep = [round(n * (1 - case["churn"])) for n in cur]
        reserve_2036 = offer["high_paid_fte_2036"] if kind == "high" else offer["central_paid_fte_2036"]
        if kind in {"base", "authorization_and_price_downside"}:
            reserve_2036 *= .66
        fte = ceil(reserve_2036 * min(1.55, max(0, (year - launch + 1) / (TARGET - launch + 1)) ** 1.45)) if opened else 0
        productive_hours = fte * 1460
        setup = offer["physical_intake_hours"] * (1 - offer["physical_savings_fraction"] if robotic else 1)
        required_review = case["hours_multiplier"] * offer["minimum_human_review_hours"]
        annual_support = offer["human_hours_per_active_case_year"]
        renewal_hours = sum(keep) * annual_support
        room = max(0, productive_hours - renewal_hours)
        cap = int(room / (setup + required_review + annual_support)) if opened else 0
        accept = []
        for geography, requested_accounts in enumerate(demand):
            if not opened or (geography and year < launch + offer["export_open_year"] - 1):
                requested_accounts = 0
            region_market = offer["export_sam"] if geography else offer["us_sam"]
            accepted = min(requested_accounts, cap - sum(accept), region_market - keep[geography])
            accept.append(accepted)
        cur = [a + b for a, b in zip(keep, accept)]
        committed = sum(accept) * (setup + required_review) + sum(cur) * annual_support
        assert committed <= productive_hours + 1e-6
        new_us.append(accept[0])
        new_export.append(accept[1])
        capacity.append({"year": year, "opened": opened, "physical_automation_qualified": robotic,
                         "contracted_fte": fte, "productive_staff_hours": productive_hours,
                         "human_review_hours_each_new": round(required_review, 6),
                         "physical_staff_hours_each_new": round(setup, 6), "retained_custody_staff_hours": round(renewal_hours, 2),
                         "all_case_staff_hours_at_year_end": round(committed, 2), "new_account_capacity": cap,
                         "u_s_new_demand": demand[0], "export_new_demand": demand[1] if year >= launch + offer["export_open_year"] - 1 else 0,
                         "u_s_new_accepted": accept[0], "export_new_accepted": accept[1], "u_s_end": cur[0], "export_end": cur[1]})
    return new_us, new_export, capacity


def cashflow(term, offer, case, us, export, capacity):
    cumulative = npv = -offer["initial_investment"] * case["cost_multiplier"]
    deficit = -cumulative
    prior_intake_working = 0
    for r, cap in zip(simulate(term, offer, case, us, export), capacity):
        opened = cap["opened"]
        cost_multiplier = case["cost_multiplier"]
        seats = r["new_us_accounts"] + r["new_non_us_accounts"]
        intake = offer["u_s_intake_fee"] * case["price_multiplier"] * (r["new_us_accounts"] + offer["export_price_fraction"] * r["new_non_us_accounts"])
        standby_rate = offer["reserve_cost_per_unspent_hour"]
        standby = max(0, cap["productive_staff_hours"] - cap["all_case_staff_hours_at_year_end"]) * standby_rate * cost_multiplier
        savings = seats * (offer["physical_intake_hours"] - cap["physical_staff_hours_each_new"]) * standby_rate * cost_multiplier if cap["physical_automation_qualified"] else 0
        rights_labor = seats * (case["hours_multiplier"] - 1) * offer["minimum_human_review_hours"] * standby_rate * cost_multiplier
        burn_reduction = (1 - term["pre_launch_fixed_fraction"]) * r["fixed_cash_opex"] if not opened else 0
        intake_working = intake * term["working_capital_fraction_of_revenue"]
        cash = r["cash_flow_before_tax_debt"] + intake - (intake_working - prior_intake_working) + savings - standby - rights_labor + burn_reduction
        prior_intake_working = intake_working
        cumulative += cash
        npv += cash / (1 + term["discount_rate"]) ** r["operating_year"]
        deficit = max(deficit, -cumulative)
        yield {**r, "qualified_operating_year": r["calendar_year"] - term["launch"] + 1 if opened else "",
               "intake_and_capture_receipts": round(intake), "physical_work_savings": round(savings), "idle_paid_custody_cost": round(standby),
               "incremental_rights_review_cost": round(rights_labor), "fixed_cash_opex": round(r["fixed_cash_opex"] - burn_reduction),
               "ending_working_capital": r["ending_working_capital"] + round(intake_working), "cash_flow_before_tax_debt": round(cash),
               "cumulative_cash_including_year_zero": round(cumulative), "peak_cash_deficit": round(deficit), "npv_including_year_zero": round(npv)}


def finance():
    years, caps, summaries, markets = [], [], [], []
    for name, offer in CONF["offers"].items():
        markets.append({k: offer[k] for k in ("unit", "us_tam", "us_sam", "export_sam", "annual_us_fee", "u_s_intake_fee", "annual_account_cost",
                                              "acquisition_and_onboarding_cost")} | {"offer":name, "u_s_recurring_tam_at_list":offer["annual_us_fee"] * offer["us_tam"]})
        for kind, case in CONF["cases"].items():
            launch = offer["first_open"] + case["launch_delay"]
            length = launch - START + CONF["qualifying_operating_years"]
            term = {**CONF["operating_terms"], "first_year": START, "launch": launch, "operating_years": length}
            ramp = list(offer["central_us_new"])
            ramp = [n if j + START >= launch else 0 for j, n in enumerate(ramp[:length])]
            assert len(ramp) == length
            target = offer["high_seller_target"] if kind == "high" else None
            demand = plan_account_sales({**offer, "central_us_new":ramp,
                                         "export_open_year":launch - START + offer["export_open_year"]},
                                        case, TARGET - START + 1, active_target=target)
            us, export, capacity = commercialization(offer, case, kind, launch, demand)
            rows = [{"offer":name, "case":kind, **r} for r in cashflow(term, offer, case, us, export, capacity)]
            years.extend(rows)
            caps.extend({"offer":name, "case":kind, **r} for r in capacity)
            target_year = rows[TARGET - START]
            end = rows[-1]
            nums = offer["verified_adults_per_paid_account"]
            conditional = {"base":0,"central":1,"high":2,"authorization_and_price_downside":0,"robotics_delayed_to_2041":1}
            subset = round(nums[conditional[kind]] * target_year["us_active_end"]) if nums else ""
            flows = sum(target_year[k] for k in ("revenue_us", "revenue_non_us", "intake_and_capture_receipts"))
            cost = sum(target_year[k] for k in ("variable_cash_cost", "fixed_cash_opex", "ongoing_cash_capex", "idle_paid_custody_cost", "incremental_rights_review_cost")) - target_year["physical_work_savings"]
            summaries.append({"offer":name,"case":kind,"first_qualified_operation":launch,"u_s_2036_active_paid_or_sponsored":target_year["us_active_end"],
                              "export_2036_active_paid_or_sponsored":target_year["non_us_active_end"],"modeled_distinct_within_offer_verified_adults":subset,
                              "global_2036_receipts":flows,"global_2036_opex_and_capex":cost,"global_2036_operating_cash":target_year["cash_flow_before_tax_debt"],
                              "initial_spend":round(offer["initial_investment"]*case["cost_multiplier"]),"peak_financing_requirement":end["peak_cash_deficit"],
                              "ten_year_npv_including_prep":end["npv_including_year_zero"],"seller_high_target":target if target else "",
                              "seller_high_shortfall":max(0,target-target_year["us_active_end"]) if target else ""})
    return {"cohorts_and_cash":years, "staffed_capacity":caps, "financial_summary":summaries, "markets":markets}


def high_supply(high):
    total = high["verified_unique_adults"]
    direct = CONF["offers"]["grounded_family_text"]
    for adults_per_archive in (1.2, 1.5, 1.9):
        for surviving_rate in (.62, .76, .88):
            prior = 0
            for year, fraction in ((2030,.13),(2032,.31),(2034,.62),(2036,1.0)):
                archives = ceil(total * fraction / adults_per_archive)
                needed = ceil((archives - prior * surviving_rate ** 2) / (1 + surviving_rate))
                human = needed * direct["minimum_human_review_hours"] + archives * direct["human_hours_per_active_case_year"]
                physical = needed * direct["physical_intake_hours"]
                yield {"effective_nonduplicated_qualifying_adults_per_archive":adults_per_archive,
                       "annual_qualifying_archive_retention":surviving_rate,"year":year,
                       "required_authorized_qualifying_archives":archives,"new_qualifying_archives_each_year_in_two_year_step":needed,
                       "national_minimum_voluntary_adult_interaction_days_in_target_quarter":round(total*fraction)*6,
                       "indicative_rights_and_active_case_fte":ceil(human/1460),
                       "indicative_total_case_fte_at_manual_intake_mix":ceil((human+physical)/1460),
                       "indicative_total_case_fte_after_qualified_automation":ceil((human+physical*(1-direct["physical_savings_fraction"]))/1460)}
                prior = archives


def coverage(high, cash):
    eligible = sorted((r["modeled_distinct_within_offer_verified_adults"] for r in cash
                       if r["case"]=="high" and r["modeled_distinct_within_offer_verified_adults"]!=""),reverse=True)
    total = high["verified_unique_adults"]
    for duplication in (0,.10,.30):
        modeled = eligible[0] + round((sum(eligible)-eligible[0])*(1-duplication))
        yield {"national_high_unique_adults":total,"duplicate_share_of_qualifying_adults_beyond_largest_offer":duplication,
               "unique_qualified_adults_covered_by_modeled_offers":modeled,"other_providers_needed_for_distinct_coverage":total-modeled}


def study_budget():
    for phase, line, n, rate in (
        ("field", "protocol, rights review and independent instrument",1,298000),
        ("field", "family recruitment, intake verification and follow-up",72,3300),
        ("field", "sequestered prompts dual condition and independent scoring",2880,88),
        ("field", "independent incident, access and shutdown replay",2,158000),
        ("reach", "probability original adult invitations across settings",78000,41),
        ("reach", "eligibility interviews, represented and excluded cohorts",41000,43),
        ("reach", "privacy-safe receipt verification and follow-up",14500,119),
        ("reach", "power, coverage adjustments, independent weighting and publication",1,704000),
    ):
        yield {"phase":phase,"activity":line,"units":n,"constant_2026_dollars_per_unit":rate,"outlay":n*rate}


def main():
    data = finance()
    denom = population(CONF["bereaved_contacts_per_death_before_deduplication"])
    cases = list(national(denom))
    high = cases[-1]
    rows = {**data, **fixtures(), **replay(denom/ADULTS), "permission_adjudication":list(authorization_examples()),
            "national_planning":cases, "loss_population_sensitivity":list(loss_sensitivity()), "sample_sizing":list(sample_sizing()),
            "high_national_supply":list(high_supply(high)),
            "high_market_coverage":list(coverage(high, data["financial_summary"])),
            "matched_comparison_examples":list(comparison_examples()), "signal_and_error_examples":list(signal_and_error_examples()),
            "independent_study_budget":list(study_budget()),"source_events":list(source_forecasts())}
    for label, values in rows.items():
        write_rows(HERE/"projections"/(label+".csv"),values)


if __name__ == "__main__":
    main()
