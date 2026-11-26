"""E-118 ten operating years and replays for national use, paid fleets and education."""

import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import history
import operations

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
START, END = P["start"], 2036
DISCOUNT, WC = P["discount_rate"], P["working_capital_fraction_of_revenue"]


def preapproval(first, amount):
    dates = list(range(START, first))
    weights = list(range(3, 3+len(dates)))
    return [{"year": y, "development_cash": round(amount*w/sum(weights)), "verified_sales": 0}
            for y,w in zip(dates,weights,strict=True)]


def cash(rows, prior):
    cumulative = -sum(r["development_cash"] for r in prior)
    peak = -cumulative
    pv = -sum(r["development_cash"]/(1+DISCOUNT)**(r["year"]-START) for r in prior)
    last_wc = 0
    for r in rows:
        wc = r["receipts"]*WC
        net = r["receipts"]-r["operating_and_capital_outlay"]-wc+last_wc
        last_wc = wc
        cumulative += net
        pv += net/(1+DISCOUNT)**(r["year"]-START)
        peak = max(peak, -cumulative)
        yield {**r,"net_cash":round(net),"cumulative_cash":round(cumulative),"external_peak_financing":round(peak),
               "net_present_value_at_2027":round(pv)}


def factories(o,c,first,plan):
    us = foreign = expansion = 0
    record = []
    for year,(asked_us,asked_ex) in enumerate(zip(*plan,strict=True),first):
        robotic = year >= c["robot_year"]
        prefix = "robot" if robotic else "manual"
        max_inputs = o[f"{prefix}_inputs"]
        max_field = o[f"{prefix}_field_hours"]
        new_effort = o["robot_field_initial" if robotic else "field_hours_initial"]
        us,foreign = (round(x*(1-c["churn"])) for x in (us,foreign))
        retained = (us+foreign)*o["retained_hours"]
        possible = max(0,min(floor(max_inputs*c["accepted_yield"]),floor((max_field-retained)/new_effort)))
        sold_us = min(asked_us,possible,o["us_sam"]-us)
        sold_ex = min(asked_ex,possible-sold_us,o["export_sam"]-foreign)
        raw = ceil((sold_us+sold_ex)/c["accepted_yield"])
        used = retained+(sold_us+sold_ex)*new_effort
        additional = max(0,raw-o["manual_inputs"]-expansion)
        expansion += additional
        us += sold_us
        foreign += sold_ex
        assert raw <= max_inputs and used <= max_field
        record.append({
            "year":year,"independently_qualified_physical_work":robotic,"field_hours_used":round(used,2),
            "field_hours_capacity":max_field,"new_us":sold_us,"new_export":sold_ex,"requested_us":asked_us,
            "requested_export":asked_ex,"physical_inputs_started":raw,"maximum_usable_input_starts":max_inputs,
            "new_qualified_tooling_slots":additional,
        })
    term = {**P,"first_year":first,"working_capital_fraction_of_revenue":0}
    m = ([r[k] for r in record] for k in ("new_us","new_export"))
    for cap,r in zip(record,simulate(term,o,c,*m),strict=True):
        product = o["price"]*c["price_multiplier"]*(cap["new_us"]+cap["new_export"]*o["export_price_fraction"])
        service = r["revenue_us"]+r["revenue_non_us"]
        labor = o["assembly_robot" if cap["independently_qualified_physical_work"] else "assembly_manual"]
        equipment = cap["physical_inputs_started"]*(o["material"]+labor)*c["cost_multiplier"]
        tools = cap["new_qualified_tooling_slots"]*o["capex_each_added_slot"]*c["cost_multiplier"]
        draw = r["variable_cash_cost"]+r["fixed_cash_opex"]+r["ongoing_cash_capex"]
        yield {
            **cap,"us_actively_supported":r["us_active_end"],"foreign_actively_supported":r["non_us_active_end"],
            "equipment_or_setup_receipts":round(product),"aftermarket_receipts":service,"cogs_and_assembly_cash":round(equipment),
            "additional_plant_capital":round(tools),"customer_support_and_fixed":draw,
            "receipts":round(product+service),"operating_and_capital_outlay":round(equipment+tools+draw),
        }


def fleet(o,c,first,orders,high):
    tails = depots = 0
    for age,demand in enumerate(orders):
        year = first+age
        robot = year>=c["robot_year"]
        cap = o["robot_launch_cap" if robot else "manual_launch_cap"]
        max_vehicles = o["robot_depot_units" if robot else "manual_depot_units"]
        retained = round(tails*(1-max(.09,c["churn"])))
        needed = max(0,ceil((retained+min(cap,demand))/max_vehicles)-depots)
        placed_depots = min(needed,o["new_depots_robot" if robot else "new_depots_manual"])
        depots += placed_depots
        opened = min(cap,demand,o["us_sam"]-retained,max(0,depots*max_vehicles-retained))
        next_tails = retained+opened
        exposure = (tails+next_tails)/2
        fill = o["high_occupied_fraction"] if high else o["base_occupied_fraction"]
        fill *= .90 if c["new_account_multiplier"]<.6 else 1
        miles = exposure*o["annual_total_miles"]
        occupied = miles*fill
        passenger = occupied*o["average_people"]
        public_income = passenger*o["price_per_passenger_mile"]*c["price_multiplier"]
        crew = o["robot_depot_labour_each" if robot else "manual_depot_labour_each"]
        office = o["first_opex"] * 1.052**age
        annual = miles*o["variable_cost_per_total_mile"]+exposure*(crew+o["annual_cover_and_continuity"])
        annual += depots*o["robot_sustaining_site_opex" if robot else "manual_sustaining_site_opex"]+office
        car_capex = opened*o["vehicle_cost"] - (tails-retained)*o["vehicle_cost"]*.13
        site_capex = placed_depots*o["depot_cost"]
        weight = c["cost_multiplier"]
        yield {
            "year":year,"independently_qualified_physical_work":robot,"orders":demand,"annual_launch_cap":cap,
            "units_put_into_service":opened,"depots_end":depots,"depot_units_capacity":depots*max_vehicles,
            "active_fleet_end":next_tails,"fleet_vehicle_year_exposure":exposure,"total_vehicle_miles":round(miles),
            "occupied_vehicle_miles":round(occupied),"empty_vehicle_miles":round(miles-occupied),"passenger_miles":round(passenger),
            "vehicle_capex_net_redeployment":round(car_capex*weight),"depot_capital":round(site_capex*weight),
            "annual_fleet_and_centre_opex":round(annual*weight),
            "steady_fleet_cash_cost_per_passenger_mile":round(annual*weight/passenger,4) if passenger else "",
            "receipts":round(public_income),"operating_and_capital_outlay":round((annual+car_capex+site_capex)*weight),
        }
        tails = next_tails


def at_2036(life,prior):
    actual = next((r for r in life if r["year"]==END),{})
    cost = next((r["development_cash"] for r in prior if r["year"]==END),0)
    return actual,{
        "receipts_2036":actual.get("receipts",0),
        "total_cash_cost_2036_excluding_wc":actual.get("operating_and_capital_outlay",0)+cost,
        "cash_2036":actual.get("net_cash",0)-cost,"peak_financing_required":life[-1]["external_peak_financing"],
        "ten_paid_year_npv_at_2027":life[-1]["net_present_value_at_2027"],
    }


def financials():
    scope = ("supplier_market","operator_market","supplier_summary","operator_summary",
             "supplier_cash","operator_cash","supplier_preapproval","operator_preapproval")
    data = {s:[] for s in scope}
    for key,o in P["suppliers"].items():
        keys = ("unit","annual_us_tam","us_sam","export_sam","price","annual_us_fee","initial_investment")
        data["supplier_market"].append({
            "offer":key,**{k:o[k] for k in keys},"annual_us_new_units_or_contracts_tam":o["price"]*o["annual_us_tam"],
            "annual_recurring_fee_at_full_stock":o["annual_us_fee"]*o["us_sam"],
        })
        for case,c in P["cases"].items():
            ids = {"offer":key,"case":case}
            first = o["first"][case]
            target = o["high"] if case.startswith("series_") else None
            ramp = plan_account_sales(o,c,END-first+1,active_target=target)
            prior = preapproval(first,o["initial_investment"]*c["cost_multiplier"])
            life = list(cash(factories(o,c,first,ramp),prior))
            row,summary = at_2036(life,prior)
            retain = row.get("us_actively_supported",0)
            data["supplier_summary"].append({
                **ids,"first_paid":first,"active_us_end_2036":retain,"active_international_end":row.get("foreign_actively_supported",0),
                **summary,"owner_series_target":target or "","missing_series_target":max(0,target-retain) if target else "",
            })
            for name,rows in (("supplier_cash",life),("supplier_preapproval",prior)):
                data[name].extend({**ids,**r} for r in rows)
    for key,o in P["operators"].items():
        gross = o["annual_total_miles"]*o["base_occupied_fraction"]*o["average_people"]*o["price_per_passenger_mile"]
        data["operator_market"].append({
            "offer":key,"measurement_unit":o["unit"],"possible_us_operated_stock":o["us_sam"],
            "new_us_opportunities_per_year":o["annual_us_tam"],"potential_eventual_foreign_stock":o["export_sam"],
            "price_per_person_mile":o["price_per_passenger_mile"],"annual_us_tam_at_base_utilization":round(o["us_sam"]*gross),
        })
        for case,c in P["cases"].items():
            ids = {"offer":key,"case":case}
            first = o["first"][case]
            high = case.startswith("series_")
            case_order = {**c,"churn":max(.09,c["churn"])}
            ramp,_ = plan_account_sales({**o,"export_open_year":20,"export_new_fraction_of_us":0},
                                       case_order,END-first+1,active_target=o["high"] if high else None)
            prior = preapproval(first,o["initial_investment"]*c["cost_multiplier"])
            life = list(cash(fleet(o,c,first,ramp,high),prior))
            row,summary=at_2036(life,prior)
            active = row.get("active_fleet_end",0)
            data["operator_summary"].append({
                **ids,"first_paid":first,"us_active_fleet_2036":active,
                "us_occupied_miles_2036":row.get("occupied_vehicle_miles",0),
                "us_passenger_miles_2036":row.get("passenger_miles",0),
                "direct_cost_each_passenger_mile_2036":row.get("steady_fleet_cash_cost_per_passenger_mile",""),
                **summary,"owner_series_target":o["high"] if high else "",
                "missing_series_target":max(0,o["high"]-active) if high else "",
            })
            for name,rows in (("operator_cash",life),("operator_preapproval",prior)):
                data[name].extend({**ids,**r} for r in rows)
    return data


def grants_ten_year():
    term = {r["case"]:r for r in operations.mobility_access_funding()}
    configs = (
        ("base_targeted_access",2029,.24,.85),
        ("central_human_supervised_mixed_service",2028,.31,.90),
        ("series_high_access_and_independent_measurement",2028,.38,.95),
        ("series_delayed_physical_automation",2028,.24,.89),
    )
    for key,first,share,coverage in configs:
        o=term[key]
        prior=0
        for index in range(10):
            year=first+index
            ratio=min(1,share+(1-share)*index/(END-first))
            users=round(o["people_receiving_contractual_coverage"]*ratio)
            delivery=users*o["covered_one_way_trips_each_year"]
            cash_cost=round(o["gross_annual_contract_cost"]*ratio)
            private=round(o["participant_employer_or_insurer_payments"]*ratio)
            observed=round(o["additional_measurement_and_independent_service_audit"]*(.5+.5*ratio))
            need = cash_cost-private+observed
            assigned=max(0, users-prior)*395
            budget=round((need+assigned)*coverage)
            yield {
                "funded_service":key,"year":year,"distinct_enrolled_people":users,"contracted_completed_ride_capacity":delivery,
                "total_program_service_cash":cash_cost,"paying_participants_and_institutional_payers":private,
                "oversight_cash":observed,"one_time_enrollment_and_access_capital":assigned,
                "public_or_shared_funder_break_even_need":need+assigned,"budget_under_illustrative_funding_fraction":budget,
                "residual_unfunded_capacity":need+assigned-budget,
            }
            prior=users


def supply_alignment(m):
    names = {
        "qualified_private_l4_retaining_manual_controls":"private_l4_stock_with_conventional_controls_end",
        "purpose_built_private_l4_without_conventional_controls":"private_l4_stock_without_conventional_controls",
        "approved_legacy_platform_conversion_and_continued_support":"cumulative_gross_conversions_already_in_private_stock",
        "dedicated_automated_ride_fleet_vehicle_supply":"shared_vehicles_end",
    }
    for case in (operations.BASE,operations.CENTRAL,operations.HIGH):
        r=list(operations.national_ramp(case))[-1]
        r["private_l4_stock_without_conventional_controls"]=r["private_l4_eligible_stock_end"]-r["private_l4_stock_with_conventional_controls_end"]
        for offer,national in names.items():
            q=next(y for y in m["supplier_summary"] if y["case"]==case.key and y["offer"]==offer)
            installed=q["active_us_end_2036"]
            assert installed<=r[national]
            yield {
                "case":case.key,"product":offer,"support_cap_measured_against":national,"national_scope_count":r[national],
                "independently_modeled_lead_us_active_end":installed,"coverage_to_source_from_other_providers":r[national]-installed,
            }


def validation_budget():
    for scope,qty,unit in (
        ("independent survey, privacy-preserving demographic and permit linkage regions",12,1100000),
        ("weather and accessibility deployment pilots on mixed ordinary road scopes",5,3400000),
        ("primary drivetrain supply, authorized controls and loss-of-fallback evidence",6,4100000),
        ("vehicle and depot production traceability, field inspection and physical robotics comparison",4,3150000),
        ("policy readiness and transit counterparties, licensed training categorization",7,780000),
    ):
        yield {"preauthority_work":scope,"quantity":qty,"cost_usd_each":unit,"total":qty*unit}


def main():
    money=financials()
    tables={
        "approved_forecasts":list(adoption.forecast()),"archived_observed_cpuc_operations":list(history.cpuc()),
        "approved_vehicular_turnover_comparisons":list(operations.source_comparison()),"national_vehicle_miles_screens":list(operations.scope_sensitivities()),
        "national_year_by_year_stock_and_utilization":[r for c in (operations.BASE,operations.CENTRAL,operations.HIGH) for r in operations.national_ramp(c)],
        "series_stress_and_denominators":list(operations.series_stress()),"physical_fleet_and_charging":list(operations.physical_fleet_requirements()),
        "same_scope_supplier_inventory":list(supply_alignment(money)),"fleet_utilization_and_unit_cash":list(operations.fleet_operating_cost()),
        "novice_subgroup_scenarios":list(adoption.novice()),"novice_national_hypotheses":list(adoption.cohort_totals()),
        "historic_licensing_cross_sections":list(adoption.historical_licensure()),
        "independent_school_pivot":list(adoption.school_transition()),"pilot_evaluation_budget":list(validation_budget()),
        "mobility_access_funding":list(operations.mobility_access_funding()),"ten_year_mobility_access_program":list(grants_ten_year()),
        "synthetic_scope_acceptance":[{"case":label,**row} for label,row in acceptance.examples().items()],
        **money,
    }
    for name,rows in tables.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
