"""Replay the signed source forecast, market adoption, and contingent delivery economics."""

from collections import namedtuple
import csv
import json
from math import ceil, floor
from pathlib import Path
import sys

from paired import power_example, trial_fixtures
from qualification import fixtures as qualification_fixtures


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
TARGET = P["reference_year"]
Gates = namedtuple("Gates", "recliner_available recliner_other bench_two bench_fewer portable road air orbit transport link modular")
FORECAST_GATES = {
    "restricted": Gates(.38,.22,.09,.03,.15,.44,.22,.66,.14,.10,.70),
    "central": Gates(.66,.43,.30,.16,.42,.73,.50,.86,.40,.20,.83),
    "fast adoption": Gates(.88,.65,.66,.46,.73,.94,.75,.97,.68,.33,.92),
}
APPROVED_UPSTREAM = {
    "restricted": (.66012762,.15879138,.4625,.36,.00725,.00172515,.000145824),
    "central": (.92357385,.49647615,.7586,.6786,.04616,.029284944,.00620906208),
    "fast adoption": (.9897459944,.8099688256,.9382,.8806,.19466,.174050732,.07870112488),
}


def forecast():
    for case, g in FORECAST_GATES.items():
        either, both, road, air, orbit, all_modes, transport_private = APPROVED_UPSTREAM[case]
        recliner = either * g.recliner_available + (1 - either) * g.recliner_other
        any_domestic = either + (1 - either) * g.recliner_other
        two = both + (either - both) * g.recliner_available
        three = both * g.recliner_available
        bench = two * g.bench_two + (1 - two) * g.bench_fewer
        domestic_bench = three * g.bench_two
        fit_transport = all_modes * g.transport
        lower, upper = max(0, domestic_bench + fit_transport - 1), min(domestic_bench, fit_transport)
        independence = domestic_bench * fit_transport
        joint = independence + g.link * (upper - independence)
        modular = (1 - any_domestic) * g.modular
        assert lower <= joint <= upper and three <= two <= any_domestic
        yield {"case": case, "exact_bed_or_sofa": either, "exact_bed_and_sofa": both, "recliner": recliner,
               "one_or_more_domestic": any_domestic, "two_or_more_domestic": two, "all_three_domestic": three,
               "bench": bench, "all_domestic_and_bench": domestic_bench, "private_across_two_domestic": two * g.portable,
               "road_same_seat_fit": road * g.road, "airline_same_seat_fit": air * g.air, "orbit_same_seat_fit": orbit * g.orbit,
               "all_transport_modes_plus_fit": fit_transport, "exact_private_transport_all_modes_e274": transport_private,
               "all_seven_settings": joint, "all_seven_lower": lower, "all_seven_upper": upper,
               "ordered_modular_alternative": modular, "integrated_share_of_ordered_comparison": any_domestic / (any_domestic + modular)}


def prior_households():
    orig = HERE.parent / "E-004-private-furniture-profile-recall" / "projections" / "household_adoption.csv"
    with orig.open(newline="") as stream:
        return {r["case"]: r for r in csv.DictReader(stream) if r["scope"] == "portable"}


def domestic_adoption():
    combinations = ((), ("bed",), ("sofa",), ("recliner",), ("bed", "sofa"), ("bed", "recliner"), ("sofa", "recliner"), ("bed", "sofa", "recliner"))
    assumptions = {
        "base": ((.9812,.0108,.00095,.0055,.00047,.00081,.00018,.00009), .08),
        "central": ((.895,.061,.009,.019,.006,.0062,.0023,.0015), .27),
        "series_high": ((.13,.19,.10,.09,.14,.10,.09,.16), .85),
    }
    upstream = prior_households()
    details, output = [], []
    for case, (fractions, transferable) in assumptions.items():
        frame = int(upstream[case]["original_occupied_homes"])
        counts = [round(frame * share) for share in fractions]
        counts[0] += frame - sum(counts)
        assert abs(sum(fractions) - 1) < 1e-9 and min(counts) >= 0
        for key, count in zip(combinations, counts, strict=True):
            details.append({"case": case, "mutually_exclusive_qualified_household_class_combination": "+".join(key) or "none",
                            "occupied_us_households": frame, "unique_households": count})
        scopes = {scope: sum(n for ks, n in zip(combinations, counts, strict=True) if scope in ks) for scope in ("bed", "sofa", "recliner")}
        for cutoff, label in ((1, "at_least_one"), (2, "at_least_two"), (3, "all_three")):
            scopes[label] = sum(n for keys, n in zip(combinations, counts, strict=True) if len(keys) >= cutoff)
        portable_ceiling = int(upstream[case]["u_s_distinct_qualified_homes"])
        scopes["private_across_two"] = min(round(scopes["at_least_two"] * transferable), portable_ceiling)
        for scope, households in scopes.items():
            output.append({"case": case, "scope": scope, "original_us_occupied_households": frame, "unique_qualified_households": households,
                           "national_household_share": round(households / frame, 9), "upper_e004_household_scope_if_portable": portable_ceiling if scope == "private_across_two" else ""})
    return details, output


def road_stock():
    for case, working, start, end, stock in (("base",1_800_000,.004,.027,.014), ("central",2_400_000,.036,.18,.065),
                                            ("series_high",2_400_000,.11,.63,.25)):
        yearly_sales = 16_000_000
        final_stock = 280_000_000
        for year in range(2027, 2037):
            progress = (year - 2027) / 9
            take = start + progress * (end - start)
            working = round(.98 * working + yearly_sales * take)
            yield {"case": case, "year": year, "assumed_us_light_vehicle_sales": yearly_sales,
                   "whole_2036_registered_stock_reference": final_stock, "all_oem_new_paid_and_verified_take_rate": round(take, 7),
                   "new_two_seat_qualified_vehicles_in_year": round(yearly_sales * take), "surviving_qualified_oem_vehicles": working,
                   "series_or_case_required_qualified_stock_2036": round(stock * final_stock) if year == TARGET else "",
                   "unmet_2036_active_stock_without_approved_other_paths": max(0, round(stock * final_stock) - working) if year == TARGET else ""}


def nonhome():
    for case, pairs, sessions, days, networks, journeys, flights, passengers in (
        ("base", 14_000, 1.2, 210, 1, 14_000, 1, 4),
        ("central", 95_000, 2.8, 265, 3, 280_000, 4, 24),
        ("series_high", 640_000, 4.2, 280, 14, 22_000_000, 16, 128),
    ):
        yield {"case": case, "independently_eligible_active_bench_pairs": pairs, "eligible_paired_visits_each_service_day": sessions,
               "verified_open_days": days, "us_bench_paired_visits_annual": round(pairs * sessions * days),
               "u_s_linked_airline_networks_with_service": networks, "u_s_linked_annual_paid_journeys_with_actual_qualified_use": journeys,
               "completed_qualifying_orbital_passenger_flights_24_months": flights, "verified_paid_passenger_by_flight_uses_24_months": passengers}


def orbital_capacity(venues):
    for row in venues:
        flights = row["completed_qualifying_orbital_passenger_flights_24_months"]
        uses = row["verified_paid_passenger_by_flight_uses_24_months"]
        seat_modules_per_cabin = ceil(uses / flights)
        for cadence in (2, 4, 8):
            cabins = ceil(flights / cadence)
            active = seat_modules_per_cabin * cabins
            spares = ceil(active * .25)
            yield {"case": row["case"], "paid_scope_flights_in_24_months": flights,
                   "verified_actual_paid_passenger_uses": uses, "completed_paid_missions_per_external_cabin_24_months": cadence,
                   "flight_and_vehicle_supply_are_external_to_this_offer": True,
                   "fully_equipped_cabins_needed": cabins, "minimum_seat_modules_per_cabin_at_full_use": seat_modules_per_cabin,
                   "approved_active_modules": active, "reserve_modules": spares,
                   "equipment_cash_at_list_excluding_launch_cabin_and_approval_real_2026": (active + spares) * P["offers"]["orbit_operator_couch"]["unit_sale"]}


def domestic_backcast(adoption):
    offer_keys = {"bed": "paired_domestic_bed", "sofa": "paired_sofa", "recliner": "single_recliner"}
    for row in adoption:
        case, scope = row["case"], row["scope"]
        if case != "series_high" or scope not in ("bed", "sofa", "recliner", "private_across_two"):
            continue
        target = row["unique_qualified_households"]
        multiplier = 1 if scope == "private_across_two" else {"bed":1.06,"sofa":1.16,"recliner":1.21}[scope]
        for survival in (.90,.95,.98):
            previous = 0
            for year, share in ((2030,.09),(2032,.26),(2034,.55),(2036,1)):
                active = round(target * share * multiplier)
                additions = ceil((active - previous * survival ** 2) / (1 + survival))
                proposed_new_tam = P["offers"][offer_keys[scope]]["annual_us_tam"] if scope in offer_keys else None
                yield {"category": scope, "original_household_retention_or_unit_survival": survival, "year": year,
                       "qualified_active_pieces_or_profiles_needed": active,
                       "annual_additions_or_requalifications_at_two_year_step": additions,
                       "proposed_annual_new_hardware_addressable_upper": proposed_new_tam if proposed_new_tam is not None else "",
                       "annual_tam_expansion_or_requalification_floor": max(0, additions - proposed_new_tam) if proposed_new_tam is not None else ""}
                previous = active


def admit(offer, case, opening, demand):
    active_us = active_export = added_slots = 0
    for year, (want_us, want_export) in enumerate(zip(*demand, strict=True), opening):
        automation = year >= case["robotic_year"]
        installed_previous = active_us + active_export
        active_us, active_export = (round(x * (1 - case["churn"])) for x in (active_us, active_export))
        backlog = want_us + want_export
        output = spares = slots = 0
        if offer["automated_starts"]:
            starts = offer["automated_starts"] if automation else offer["conventional_starts"]
            output = floor(starts * case["yield_fraction"])
            spares = ceil(installed_previous * offer["warranty_fraction"])
            backlog = min(backlog, max(0, output - spares))
        new_us = min(want_us, offer["us_sam"] - active_us, backlog)
        new_export = min(want_export, offer["export_sam"] - active_export, backlog - new_us)
        if automation and offer["conventional_starts"]:
            slots = max(0, new_us + new_export + spares - offer["conventional_starts"] - added_slots)
            added_slots += slots
        active_us += new_us
        active_export += new_export
        yield {"year": year, "automated_physical_work_independently_ready": automation,
               "requested_us_units": want_us, "requested_export_units": want_export, "delivered_us_units": new_us,
               "delivered_export_units": new_export, "shippable_units_after_yield": output,
               "required_reserve_units": spares, "paid_new_tooling_slots": slots}


def financial_flows(offer, case, opening, delivery):
    customer = simulate({**P, "first_year": opening}, offer, case, [r["delivered_us_units"] for r in delivery],
                        [r["delivered_export_units"] for r in delivery])
    cumulative = npv = -offer["initial_investment"] * case["cost_multiplier"]
    peak = -cumulative
    last_wc = 0
    for row, d in zip(customer, delivery, strict=True):
        u, e = d["delivered_us_units"], d["delivered_export_units"]
        sold = u + e
        assembled = sold + d["required_reserve_units"]
        equipment = offer["unit_sale"] * case["price_multiplier"] * (u + e * offer["export_price_fraction"])
        tooling = d["paid_new_tooling_slots"] * offer["tooling_per_slot"] * case["cost_multiplier"]
        labor = offer["robot_cost"] if d["automated_physical_work_independently_ready"] else offer["convention_cost"]
        cost = (offer["part_cost"] / case["yield_fraction"] + labor + offer["logistics"]) * assembled * case["cost_multiplier"]
        wc = P["working_capital_fraction_of_revenue"] * equipment
        flow = row["cash_flow_before_tax_debt"] + equipment - tooling - cost - (wc - last_wc)
        last_wc = wc
        cumulative += flow
        npv += flow / (1 + P["discount_rate"]) ** row["operating_year"]
        peak = max(peak, -cumulative)
        if offer["unit_sale"]:
            assert assembled <= d["shippable_units_after_yield"]
        yield {**row, "equipment_sales": round(equipment), "handling_parts_and_replacements": round(cost),
               "physical_tooling_capex": round(tooling), "ending_working_capital": row["ending_working_capital"] + round(wc),
               "cash_flow_before_tax_debt": round(flow), "cumulative_cash_including_year_zero": round(cumulative),
               "peak_cash_deficit": round(peak), "npv_including_year_zero": round(npv)}


def finance():
    annual, summary, production, markets = [], [], [], []
    for name, offer in P["offers"].items():
        keys = ("unit","annual_us_tam","us_sam","export_sam","unit_sale","annual_us_fee","part_cost","convention_cost","robot_cost","logistics")
        markets.append({"offer": name, **{k: offer[k] for k in keys},
                        "annual_us_new_tam_at_list_including_first_year_support_cash_equivalent": offer["annual_us_tam"] * (offer["unit_sale"] + offer["annual_us_fee"])})
        for label, case in P["cases"].items():
            opening = offer["launch"] + case["delay"]
            t = TARGET - opening + 1
            requested = offer["high_target"] if label == "series_high" else None
            delivery = list(admit(offer, case, opening, plan_account_sales(offer, case, t, active_target=requested)))
            all_cash = list(financial_flows(offer, case, opening, delivery))
            identity = {"offer": name, "case": label}
            production.extend({**identity, **r} for r in delivery)
            annual.extend({**identity, **r} for r in all_cash)
            y = all_cash[t - 1]
            receipts = sum(y[k] for k in ("revenue_us", "revenue_non_us", "equipment_sales"))
            spend = sum(y[k] for k in ("variable_cash_cost", "fixed_cash_opex", "ongoing_cash_capex", "handling_parts_and_replacements", "physical_tooling_capex"))
            summary.append({**identity, "first_paid_year": opening, "active_us_2036": y["us_active_end"], "active_outside_us_2036": y["non_us_active_end"],
                            "new_paid_us_2036": y["new_us_accounts"], "worldwide_receipts_2036": receipts,
                            "worldwide_cash_spend_2036_without_working_capital": spend,
                            "worldwide_net_cash_2036": y["cash_flow_before_tax_debt"], "peak_capital_10y": all_cash[-1]["peak_cash_deficit"],
                            "10y_npv": all_cash[-1]["npv_including_year_zero"], "offer_high_required_active_us": requested or "",
                            "offer_high_misses_active_us": max(0, (requested or 0) - y["us_active_end"]) if requested else ""})
    return {"annual_cash": annual, "cash_summary": summary, "production_limits": production, "market_terms": markets}


def national_gaps(adoption, venues, road, accounts):
    high = {r["scope"]:r["unique_qualified_households"] for r in adoption if r["case"] == "series_high"}
    paid = {r["offer"]:r["active_us_2036"] for r in accounts if r["case"] == "series_high"}
    outside = next(r for r in venues if r["case"] == "series_high")
    annual_journeys = outside["u_s_linked_annual_paid_journeys_with_actual_qualified_use"]
    per_seat_annual = 1.6 * 330 * .65
    target_air = ceil(annual_journeys / per_seat_annual)
    upper_air_supply = floor(paid["airline_approved_seat"] * .72)
    national_road = next(r["series_or_case_required_qualified_stock_2036"] for r in road if r["case"] == "series_high" and r["year"] == TARGET)
    for scope, target, covered, unit in (
        ("bed",high["bed"],floor(paid["paired_domestic_bed"]*.83/1.06),"unique homes"),
        ("sofa",high["sofa"],floor(paid["paired_sofa"]*.82/1.16),"unique homes"),
        ("recliner",high["recliner"],floor(paid["single_recliner"]*.80/1.21),"unique homes"),
        ("private_across_two",high["private_across_two"],floor(paid["private_cross_class_profile"]*.73/1.45),"unique homes"),
        ("bench",outside["independently_eligible_active_bench_pairs"],floor(paid["two_place_bench"]*.81),"bench pairs"),
        ("road",national_road,floor(paid["road_oem_pair"]*.84),"independently approved two-seat vehicles"),
        ("airline",target_air,upper_air_supply,"independently approved use-equivalent seats under modeled service levels"),
    ):
        yield {"scope":scope,"independent_units":unit,"national_high_required":target,
               "estimated_qualified_us_units_supplied_by_modeled_lead_offer": covered,
               "other_verified_providers_required_before_limited_modular_substitution": max(0,target-covered)}


def realized_scope_by_case(adoption, venues, accounts):
    household = {(r["case"], r["scope"]):r["unique_qualified_households"] for r in adoption}
    counts = {r["case"]:r["independently_eligible_active_bench_pairs"] for r in venues}
    inputs = {
        "paired_domestic_bed": ("bed", 1.06, (.68,.77,.83)),
        "paired_sofa": ("sofa", 1.16, (.38,.68,.82)),
        "single_recliner": ("recliner", 1.21, (.59,.71,.80)),
        "private_cross_class_profile": ("private_across_two", 1.45, (.01,.20,.73)),
        "two_place_bench": ("bench", 1, (.60,.71,.81)),
    }
    for r in accounts:
        case, offer = r["case"], r["offer"]
        if case not in ("base","central","series_high") or offer not in inputs:
            continue
        scope, per_unit, rates = inputs[offer]
        rate = rates[("base","central","series_high").index(case)]
        strict = floor(r["active_us_2036"] * rate / per_unit)
        market = counts[case] if scope == "bench" else household[case, scope]
        assert strict <= market
        yield {"case":case,"offer":offer,"scope":scope,"paid_active_items_or_accounts":r["active_us_2036"],
               "verified_recurring_fraction":rate,"paid_unit_multiplicity_in_verified_denominator":per_unit,
               "qualified_home_or_bench_units_from_lead_offer":strict,"all_us_qualified_home_or_bench_units":market}


def bench_funding(venues):
    for row in venues:
        case = row["case"]
        target = row["independently_eligible_active_bench_pairs"]
        use = row["us_bench_paired_visits_annual"]
        for replacement_and_expansion_rate, unit_equipment_install, annual_site_cost in ((.07,3800,390),(.13,5600,715),(.22,8200,1340)):
            installations = ceil(round(target * replacement_and_expansion_rate, 8))
            total = installations * unit_equipment_install + target * annual_site_cost
            yield {"case":case,"eligible_pairs":target,"verified_annual_uses":use,"installation_rate":replacement_and_expansion_rate,
                   "real_cost_per_new_or_replaced_unit":unit_equipment_install,"installations_in_year":installations,
                   "annual_municipal_or_facility_service_per_unit":annual_site_cost,"annual_funded_delivery_cash":total,
                   "funder_cost_per_qualifying_paired_session":round(total/use,5)}


def bench_funding_over_time(venues):
    for row in venues:
        prior = 0
        present_value = 0
        total_cash = 0
        for year, share in enumerate((.01,.035,.085,.18,.32,.53,.75,1,1.10,1.19), 2029):
            active = round(share * row["independently_eligible_active_bench_pairs"])
            required = ceil(active - prior * .93)
            verified_uses = round(active * row["eligible_paired_visits_each_service_day"] * row["verified_open_days"])
            physical = 5600 * required
            operations = 715 * active
            cash = physical + operations
            total_cash += cash
            present_value += cash / (1 + P["discount_rate"]) ** (year - 2028)
            yield {"case":row["case"],"year":year,"verified_installed_units_in_operation":active,
                   "additional_or_replaced_units_qualified_in_year":required,"modeled_qualified_paired_uses":verified_uses,
                   "cash_for_installations":physical,"annual_operations_and_warranty_cash":operations,
                   "total_annual_cash":cash,"total_real_cash_over_duration":total_cash,
                   "discounted_public_budget_from_2028":round(present_value)}
            prior = active


def study():
    for name, n, price in (
        ("domestic sample and independent installed design matrix",6,780000),
        ("two bench operators and multiple service envelopes",2,1080000),
        ("road-approved same-VIN audits and occupied qualification",2,1750000),
        ("separate two airline layouts and approval evidence",2,2240000),
        ("external orbital operator instrumentation and independent passenger evidence",1,6700000),
        ("portable preference and recovery plus privacy assurance",10,85000),
        ("occupant evidence and de-identified independent adjudication",1,675000),
    ):
        yield {"scope":name,"independent_project_units":n,"constant_2026_budget_per_unit":price,"total_planning_cost":n*price}


def main():
    d, adoption = domestic_adoption()
    venues, road = list(nonhome()), list(road_stock())
    money = finance()
    power = []
    for efficiency in (.70,.85,.95):
        for cop in (.9,1.5,2.2):
            power.append({"warm_delivery_efficiency":efficiency,"cooling_ratio_delivered_per_watt":cop,**power_example(efficiency,cop)})
    rows = {"source_forecast":list(forecast()),"paired_physics":list(trial_fixtures()),
            "independent_original_scope_cases":list(qualification_fixtures()),"paired_power":power,
            "domestic_household_combinations":d,"domestic_adoption":adoption,"road_fleet_cohorts":road,
            "bench_and_transport_adoption":venues,"domestic_high_backcast":list(domestic_backcast(adoption)),
            "orbital_external_capacity":list(orbital_capacity(venues)),
            "national_high_provider_gaps":list(national_gaps(adoption,venues,road,money["cash_summary"])),
            "qualified_provider_coverage_by_case":list(realized_scope_by_case(adoption,venues,money["cash_summary"])),
            "bench_public_or_facility_funding":list(bench_funding(venues)),
            "bench_public_annual_budget":list(bench_funding_over_time(venues)),
            "independent_acceptance_budget":list(study()),**money}
    for filename, result in rows.items():
        write_rows(HERE / "projections" / f"{filename}.csv", result)


if __name__ == "__main__":
    main()
