"""Repeat commercial cash, bounded environmental outcomes and programme finance."""

from csv import DictReader
from pathlib import Path
import sys

import engineering as e

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START, TARGET, TEN = 2027, 2036, 10
RATE = .12
CASE = (
    ("base", "base", .15, .95, 1.105, 1, False), ("central", "central", .105, 1, 1, 1, False),
    ("adjacent_high", "high", .08, 1, .97, 1, False), ("central_slow_procurement", "central", .17, .92, 1.175, .60, False),
    ("central_manual", "central", .105, 1, 1.055, 1, True), ("adjacent_high_manual", "high", .08, 1, 1.05, 1, True),
)


def load(file):
    with (HERE / file).open(newline="") as stream:
        for row in DictReader(stream):
            yield {key: decode(key, value) for key, value in row.items()}


def decode(key, value):
    if key in {"case", "offer", "unit"}:
        return value
    if "|" in value:
        return [int(x) for x in value.split("|")]
    return float(value) if "." in value else int(value)


def markets(offers):
    for p in offers:
        us, export, fee = (p[k] for k in ("us_sam", "export_sam", "annual_us_fee"))
        yield dict(offer=p["offer"], unit=p["unit"], us_eligible_stock=us, global_eligible_stock=us+export,
                   us_annual_tam=us*fee, global_annual_tam=round(fee*(us+export*p["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        first = p["opening_year"]
        term = dict(first_year=first, operating_years=TEN, discount_rate=RATE, working_capital_fraction_of_revenue=.105)
        offset = first-START
        for flag, branch, churn, price, costs, demand, manual in CASE:
            schedule = p[f"{branch}_us"][offset:]
            schedule += [round(schedule[-1]*1.07**n) for n in range(1, offset+1)]
            offer = {**p, "central_us_new": schedule, "fixed_opex_annual_growth": .026}
            settings = dict(churn=churn, price_multiplier=price, cost_multiplier=costs, new_account_multiplier=demand)
            us, xp = plan_account_sales(offer, settings, TEN)
            if manual:
                fraction = 1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0, 2033-first), TEN):
                    us[i], xp[i] = round(us[i]*fraction), round(xp[i]*fraction)
            for row in simulate(term, offer, settings, us, xp):
                yield {"case": flag, "offer": p["offer"], **row}


def programmes(settings):
    for p in settings:
        first = p["first_service"]
        prior_acres = pv = cumulative = peak = 0
        for year in range(START, first+TEN):
            duration = max(0, year-first+1)
            # Complete site buildout by the end of 2034, ahead of both performance years.
            ramp = min(1, duration/(2034-first+1))
            sites, ops, stations, wet = (round(p[k]*ramp) for k in ("sites", "operators", "river_sites", "wet_waste_tons"))
            acres = round(ramp*p["acres"], 3)
            target_t = ramp*p["annual_river_base_metric_t"]*p["target_river_reduction_lb"]
            normalized_terminal_gain = wet*p["baseline_terminal_waste_share"]*p["target_disposal_reduction_lb"]
            yds = max(0, acres-prior_acres)*p["declared_soil_depth_ft"]*e.SQUARE_FEET_PER_ACRE/e.CUBIC_FEET_PER_CUBIC_YARD
            prior_acres = acres
            reach = ramp*p["river_extent_km"]
            live = p["miniature_pathway_operating_start"] and year>=p["miniature_pathway_operating_start"]
            opened = p["open_approval_target"] if live else 0
            contained = p["contained_approval_target"] if live else 0
            if p["target_river_reduction_lb"]<.30 and contained>1:
                contained -= 1
            core_scope = (acres>=10 and sites>=3 and ops>=2 and reach>=10 and stations>=2
                          and p["target_river_reduction_lb"]>=.30 and wet>=10000
                          and p["target_disposal_reduction_lb"]>=.20 and p["biological_gate_target_share"]>=.10)
            prelim = round(p["initial_integration"]/(first-START)) if year<first else 0
            soil = sites*p["soil_site_cost"] + yds*p["soil_per_yd"]
            river = stations*p["river_stations_cost"] + target_t*p["river_per_target_t"]
            waste = wet*p["annual_waste_per_ingress_t"]
            device = (opened+contained)*p["per_device_lane_test_cost"]
            reduction = .075 if year>=p["robotics_year"] else 0
            total = round(prelim+p["fixed_overhead"]+(soil+river+waste+device)*(1-reduction))
            fund = round(total*p["sponsor_share"])
            gap = total-fund
            cumulative-=gap
            peak = max(peak,-cumulative)
            pv-=gap/(1+RATE)**(year-START)
            yield dict(case=p["case"],year=year,operating_year=duration,soil_sites=sites,independent_soil_buyers=ops,
                       acres_prepared_before_outcome_verification=acres,new_earthworks_cubic_yards=round(yds),
                       independent_watershed_stations_target=stations,reach_km=round(reach,2),
                       design_pollutant_mass_reduction_lb_metric_t=round(target_t,3),waste_ingress_wet_short_tons=wet,
                       expected_moisture_normalized_terminal_gain_at_lower_target=round(normalized_terminal_gain,2),
                       managed_numeric_targets_clear=core_scope,authorized_open_test_lanes_target=opened,
                       isolated_test_lanes_target=contained,
                       conditional_open_portfolio_numeric_targets_clear=core_scope and opened==3
                                                                       and p["device_gain_target_share"]>=.10,
                       upfront_integration=prelim,soil_budget_before_shared_adjustments=round(soil),
                       river_budget_before_shared_adjustments=round(river),waste_budget_before_shared_adjustments=round(waste),
                       device_test_budget_before_shared_adjustments=device,programme_total_cost=total,
                       model_partner_funding=fund,unfunded=gap,discounted_cash_after_partner=round(pv),peak_residual_funding=peak)


def main():
    products = list(load("offers.csv"))
    cash = list(commercial(products))
    funded = list(programmes(load("programme.csv")))
    archive=dict(approved_forecast=list(e.approved_forecast()),soil_volumes=list(e.soil_quantity()),
                 watershed_balance=list(e.watershed_load()),matched_waste_disposal=list(e.matched_waste()),
                 market=list(markets(products)),commercial_cash=cash,
                 commercial_2036=[r for r in cash if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in cash if r["operating_year"]==TEN],
                 funded_programmes=funded,paired_performance_years=[r for r in funded if r["year"] in (2035,2036)],
                 funded_year_10=[r for r in funded if r["operating_year"]==TEN])
    for name, values in archive.items():
        write_rows(HERE/"projections"/(name+".csv"), values)


if __name__=="__main__":
    main()
