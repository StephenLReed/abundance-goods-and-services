"""Project separate operator funds, subscription offers and qualification sensitivities."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START = 2027
TARGET = 2036
TERM = dict(first_year=START, operating_years=10, discount_rate=.12, working_capital_fraction_of_revenue=.08)
OFFER_CASES = (
    ("base", "base", .14, .95, 1.10, 1, False),
    ("central", "central", .10, 1, 1, 1, False),
    ("adjacent_distribution_high", "high", .08, 1, .97, 1, False),
    ("central_weak_conversion", "central", .15, .92, 1.14, .61, False),
    ("central_delay_physical_automation", "central", .10, 1, 1.07, 1, True),
    ("adjacent_high_delay_physical_automation", "high", .08, 1, 1.05, 1, True),
)


def load(name):
    with (HERE / name).open(newline="") as stream:
        for row in DictReader(stream):
            yield {k: parse(k, v) for k, v in row.items()}


def parse(key, value):
    if key in {"scenario", "embodiment", "offer", "unit"}:
        return value
    if "|" in value:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def eligible_markets(offers):
    for r in offers:
        u, export, fee = (r[k] for k in ("us_sam", "export_sam", "annual_us_fee"))
        yield dict(offer=r["offer"], commercial_unit=r["unit"], us_eligible_accounts=u, global_eligible_accounts=u+export,
                   us_annual_tam=u*fee, global_annual_tam=round(u*fee+export*fee*r["export_price_fraction"]))


def commercial(offers):
    for r in offers:
        for label, branch, churn, price, cost, multiplier, delayed in OFFER_CASES:
            offer = {**r, "central_us_new": r[f"{branch}_us"], "fixed_opex_annual_growth": .022}
            scenario = dict(churn=churn, price_multiplier=price, cost_multiplier=cost, new_account_multiplier=multiplier)
            us, more = plan_account_sales(offer, scenario, TERM["operating_years"])
            if delayed:
                eligible = 1- offer["robot_dependent_new_account_fraction"]
                for i in range(6, TERM["operating_years"]):
                    us[i], more[i] = round(us[i]*eligible), round(more[i]*eligible)
            for row in simulate(TERM, offer, scenario, us, more):
                yield {"offer": r["offer"], "case": label, **row}


def pipeline(row, year):
    """One animal allocation per host departure. No veterinary eligibility rounding at launch."""
    if year == TARGET:
        return tuple(row[key] for key in ("offered_2036", "requested_2036", "referrals_2036", "approved_slots_2036",
                                          "transported_2036", "welfare_pass_2036", "dogs_2036", "accounts_2036",
                                          "earth_2036", "earth_dogs_2036", "earth_accounts_2036"))
    if year < row["first_year"] or year < TARGET:
        early_earth = max(0, row["earth_2036"]-1) if year >= row["first_year"] else 0
        return (0, 0, early_earth, 0, 0, 0, 0, 0, early_earth, int(bool(early_earth)), int(bool(early_earth)))
    slots = min(row["annual_after_2036"], row["approved_slots_2036"] + year-TARGET)
    operational = bool(row["annual_after_2036"])
    offered = slots + 1 if operational else 0
    referrals = row["referrals_2036"] + 2 * (year - TARGET)
    interested = round(referrals * row["eligible_fast_fraction"]) if operational else 0
    booked = min(slots, interested)
    completed = round(booked * row["completed_fraction"])
    verified = round(completed * row["pass_fraction"])
    distinct = max(0, verified-1)
    earthly = row["earth_2036"] + int(bool(row["earth_2036"]) and year > TARGET+2)
    return offered, interested, referrals, booked, completed, verified, distinct, distinct, earthly, earthly, earthly


def worksites(assumptions):
    for row in assumptions:
        cumulative = pv = peak_gap = 0
        for year in range(START, row["first_year"] + 10):
            offered, requested, referrals, booked, outward, qualifying, dogs, accounts, earth, earth_dogs, earth_accounts = pipeline(row, year)
            assert qualifying <= outward <= booked <= min(requested, offered) <= referrals or not (offered or booked)
            assert max(dogs, accounts) <= qualifying and max(earth_dogs, earth_accounts) <= earth
            prelaunch = row["annual_hold"] * (.30 if year < row["first_year"] else 1.022 ** (year-row["first_year"]))
            develop = row["development"] / (row["first_year"]-START) if year < row["first_year"] else 0
            kit = row["fit_capex"] if year == row["fit_year"] else 0
            direct = row["slot_cost"]*booked + row["mission_cost"]*outward + row["earth_cost"]*earth
            reduce = row["automation_share"] * row["priced_robot_cost_reduction"] if year >= row["robot_ready"] else 0
            variable = direct * (1-reduce)
            gross = round(prelaunch + develop + kit + variable)
            premium = row["customer_charge"] * outward
            award = min(max(0, gross-premium), row["annual_partner_support"])
            residual = gross-premium-award
            cumulative -= residual
            pv -= residual / (1 + TERM["discount_rate"])**(year-START)
            peak_gap = max(peak_gap, -cumulative)
            yield dict(case=row["scenario"], embodiment=row["embodiment"], year=year,
                       programme_year=max(0, year-row["first_year"]+1), offered_increments=offered,
                       candidate_pet_requests=requested, general_referrals=referrals, booked=booked, transported=outward,
                       independently_qualifying_target=qualifying, distinct_companion_dog_target=dogs,
                       distinct_companion_account_target=accounts, earth_care_trips=earth,
                       earth_care_distinct_dogs_target=earth_dogs, earth_care_distinct_accounts_target=earth_accounts,
                       fixed_readiness=round(prelaunch), development=round(develop), fit_and_equipment=kit,
                       allocated_direct=round(variable), qualified_automation_savings=round(direct-variable),
                       total_budget=gross, premium_receipts=premium, assumed_partner_funding=award, unallocated=residual,
                       cumulative_cash_after_expected_partner=cumulative, discounted_cash_after_expected_partner=round(pv),
                       peak_residual_cash_need=peak_gap,
                       gross_cost_per_transported=round(gross/outward) if outward else "",
                       full_cash_recovery_premium_after_partner=round((gross-award)/outward) if outward else "")


def host_ceiling():
    """Eligible paid companion departures, not seats or U.S. pet-owning households."""
    for geography, eligible, price in (("US", 14, 640000), ("export_when_local_permission_is_obtained", 13, 570000)):
        yield dict(geography=geography, annual_eligible_host_departures=eligible,
                   model_price_per_addon=price, annual_ceiling=eligible*price)


def main():
    offers = list(load("offers.csv"))
    host = list(worksites(load("scenarios.csv")))
    cash = list(commercial(offers))
    output = dict(forecast=list(engineering.forecast()), environment=list(engineering.environment()),
                  exposure_confidence=list(engineering.evidence_size()), schedule_sensitivity=list(engineering.scheduling()),
                  host_ceiling=list(host_ceiling()), host_programme=host,
                  host_2036=[r for r in host if r["year"]==TARGET],
                  host_end_state=[r for r in host if r["programme_year"]==10],
                  commercial_markets=list(eligible_markets(offers)), commercial_cash=cash,
                  commercial_summary=[r for r in cash if r["calendar_year"]==TARGET])
    for name, rows in output.items():
        write_rows(HERE/"projections"/(name+".csv"), rows)


if __name__ == "__main__":
    main()
