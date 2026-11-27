"""Budget public care and distinct recurring service contracts in real 2026 USD."""

from csv import DictReader
from math import ceil
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

START = 2027
TARGET = 2036
TERM = 10
RATE = .12
RAMP = (.008,.025,.065,.14,.24,.39,.82,1.,1.013,1.026)
CASES = (("base","base",.17,.92,1.13,1,False), ("central","central",.12,1,1,1,False),
         ("high_adjacent","high",.09,1,.97,1,False), ("buyer_delay","central",.16,.94,1.12,.63,False),
         ("central_late_robotics","central",.12,1,1.07,1,True),
         ("high_late_robotics","high",.09,1,1.06,1,True))


def read_value(key, val):
    if key in {"case","offer","unit"}:
        return val
    if "|" in val:
        return [int(n) for n in val.split("|")]
    return float(val) if "." in val else int(val)


def load_csv(name):
    with (HERE/name).open(newline="") as f:
        return [{key: read_value(key,val) for key,val in row.items()} for row in DictReader(f)]


def market(offers):
    for p in offers:
        us, other, price = p["us_accounts"], p["export_accounts"], p["us_fee"]
        yield dict(offer=p["offer"], us_buyers=us, global_buyers=us+other,
                   us_annual_tam=us*price, global_annual_tam=round(price*(us+other*p["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        opening = p["opening"]
        term = dict(first_year=opening, operating_years=TERM, discount_rate=RATE,
                    working_capital_fraction_of_revenue=.085)
        for label, trend, churn, price, cost, conversion, late in CASES:
            plan = p[trend]
            offer = {**p, "annual_us_fee":p["us_fee"], "central_us_new":plan,
                     "us_sam":p["us_accounts"], "export_sam":p["export_accounts"], "fixed_opex_annual_growth":.025}
            case = dict(churn=churn, price_multiplier=price, cost_multiplier=cost, new_account_multiplier=conversion)
            us, ex = plan_account_sales(offer, case, TERM)
            if late:
                share = 1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-opening), TERM):
                    us[i], ex[i] = round(us[i]*share), round(ex[i]*share)
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"], case=label, **row)


def programme(rows):
    for p in rows:
        opening = p["opening"]
        cumulative_gap = pv_gap = prior_sites = covered_ramp = 0
        for year in range(START,opening+TERM):
            age = max(0,year-opening+1)
            ramp = RAMP[age-1] if age else 0
            # The target window starts in October 2035. Its capacity must be ready before the first full quarter.
            if p["guarantee_from_year"] and year == 2035:
                covered_ramp = 1
            else:
                covered_ramp = ramp
            access = round(p["access_m"]*1e6*covered_ramp)
            homes = round(p["households_m"]*1e6*covered_ramp)
            local_floor = min(1, p["worst_division_access"]*covered_ramp)
            visits = round(access*p["episodes_per_accessed"])
            machine = round(visits*p["primary_machine_share"])
            clinician = visits-machine
            need = round(machine*p["machine_referral_share"])
            slots = round(p["staffed_handoff_capacity_m"]*1e6*covered_ramp)
            accepted = min(need,slots)
            staff_time = (machine*p["machine_minutes"]+clinician*p["clinician_minutes"])/60
            receiving_time = accepted*p["handoff_minutes"]/60
            sites = ceil(visits*p["assisted_episode_share"]/p["episodes_per_site_year"])
            new_kits = max(0,sites-prior_sites)*p["kits_per_site"]
            installed_kits = sites*p["kits_per_site"]
            prior_sites = sites
            prep = round(p["prep"]/(opening-START)) if year<opening else 0
            physical = p["kit_installation"]*(.93 if year>=p["robotics_year"] else 1)
            physical_cost = round((new_kits+installed_kits*.12)*physical)
            clinical_cost = round(machine*p["machine_variable_cost"]+clinician*p["primary_variable_cost"])
            external_cost = accepted*p["external_slot_cost"]
            core = round(p["annual_core_at_scale"]*(.11+.89*covered_ramp)) if age else 0
            costs = prep+physical_cost+clinical_cost+external_cost+core
            transfers = round(costs*p["existing_payer_transfer_fraction"])
            federal = round(costs*p["new_federal_fraction"])
            local_gap = costs-transfers-federal
            cumulative_gap += local_gap
            pv_gap += local_gap/(1+RATE)**(year-START)
            yield dict(case=p["case"], year=year, operating_year=age, practical_resident_target=access,
                       practical_household_target=homes, least_division_target=round(local_floor,5),
                       original_episodes=visits, machine_first_target=machine, clinician_first_target=clinician,
                       externally_qualified_referrals_needed=need, separately_staffed_slots=slots,
                       referral_capacity_shortfall=need-accepted, core_clinician_fte=ceil(staff_time/1450),
                       receiving_clinician_fte=ceil(receiving_time/1450), assisted_sites=sites,
                       newly_built_or_installed_kits=new_kits, installed_kits=installed_kits, startup_capex=prep,
                       hardware_installation_and_replacement=physical_cost, primary_provider_cost=clinical_cost,
                       funded_external_capacity=external_cost, central_programme_opex=core, total_cost=costs,
                       planned_existing_payer_transfer=transfers, proposed_new_federal=federal,
                       residual_funding=local_gap, cumulative_residual=cumulative_gap, pv_residual=round(pv_gap),
                       assumed_guarantee_in_force=bool(p["guarantee_from_year"] and year>=p["guarantee_from_year"]),
                       point_scope_and_capacity_target=bool(p["guarantee_from_year"] and year>=p["guarantee_from_year"]
                           and access>=264_000_000 and homes>71_000_000 and local_floor>=.5
                           and p["primary_machine_share"]>=.6 and need==accepted))


def main():
    offers = load_csv("offers.csv")
    operations = list(programme(load_csv("programme.csv")))
    contracts = list(commercial(offers))
    results = dict(markets=list(market(offers)), commercial_cash=contracts,
                   commercial_2036=[r for r in contracts if r["calendar_year"]==TARGET],
                   commercial_year_10=[r for r in contracts if r["operating_year"]==TERM],
                   programme_cash=operations,programme_2036=[r for r in operations if r["year"]==TARGET],
                   programme_year_10=[r for r in operations if r["operating_year"]==TERM],
                   household_sensitivity=list(engineering.households()),
                   capacity_sensitivity=list(engineering.personnel()), cost_sensitivity=list(engineering.sizing()))
    for name, rows in results.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__ == "__main__":
    main()
