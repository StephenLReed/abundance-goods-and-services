"""Replay E-005 milestone odds, eligible homes, capacity, and ten-year business cases."""

from collections import namedtuple
import csv
import json
from math import ceil, exp, floor, log
from pathlib import Path
import sys

import departure
import field


HERE = Path(__file__).resolve().parent
PORTFOLIO = HERE.parents[1] / "portfolio"
sys.path.insert(0, str(PORTFOLIO))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
TARGET = P["reference_year"]
Gate = namedtuple("Gate", "guest closure strict never preseat neutral manual")
STATES = {
    "restricted": (.32, .018549695815675317, .09977455623701471,
                   Gate(.60, .53, .38, .49, .24, .29, .76), Gate(.74, .68, .51, .62, .38, .45, .87)),
    "central": (.63, .12523974901310075, .4007432702410817,
                Gate(.78, .65, .46, .58, .41, .35, .85), Gate(.90, .84, .66, .73, .65, .54, .93)),
    "fast_manufacturing": (.83, .3309921872120276, .7196720897778787,
                           Gate(.90, .81, .62, .71, .63, .52, .93), Gate(.97, .94, .85, .89, .86, .75, .97)),
}


def parent_rows(filename):
    with (HERE.parent / "E-004-private-furniture-profile-recall" / "projections" / f"{filename}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def layers(parent, gate):
    guest = parent * gate.guest
    closure = guest * gate.closure
    strict = closure * gate.strict
    yield from (parent, guest, closure, strict, strict * gate.never, strict * gate.preseat, strict * gate.neutral)


SCOPE = ("prior_e004_portable", "temporary_guest", "end_use_on_departure", "strict_departure",
         "never_wrote_recoverable", "strict_and_preseat", "strict_and_five_minute_neutral")


def forecast():
    imported = {row["case"]: float(row["portable_independent"]) for row in parent_rows("source_forecast")}
    for case, (w, low, high, a, b) in STATES.items():
        joint = [(1 - w) * x + w * y for x, y in zip(layers(low, a), layers(high, b), strict=True)]
        ordered_manual = (1 - w) * (low - low * a.guest * a.closure * a.strict) * a.manual
        ordered_manual += w * (high - high * b.guest * b.closure * b.strict) * b.manual
        assert abs(joint[0] - imported[case]) < 1e-9
        assert joint[3] + ordered_manual <= joint[0]
        yield {"case": case, **dict(zip(SCOPE, (round(x, 10) for x in joint), strict=True)),
               "ordered_local_manual_comparator": round(ordered_manual, 10),
               "strict_share_of_ordered_qualified_comparators": round(joint[3] / (joint[3] + ordered_manual), 10)}


def adoption():
    for row in parent_rows("household_adoption"):
        if row["scope"] != "portable":
            continue
        case = row["case"]
        parent = int(row["u_s_distinct_qualified_homes"])
        population = int(row["original_occupied_homes"])
        per_home = float(row["active_holders_per_using_home"])
        gate = Gate(*P["guest_use"][case], 0)
        for scope, value in zip(SCOPE, layers(parent, gate), strict=True):
            homes = round(value)
            yield {"case": case, "scope": scope, "original_occupied_us_homes": population,
                   "e004_distinct_portable_homes_upper": parent, "qualifying_distinct_home_or_original_user_network": homes,
                   "qualifying_share_of_original_us_homes": round(homes / population, 9),
                   "active_portable_holders_in_those_networks": round(homes * per_home),
                   "modeled_gate_values_for_case": "/".join(f"{x:g}" for x in gate[:-1])}


def scale(adoption_rows):
    strict = {r["case"]: r for r in adoption_rows if r["scope"] == "strict_departure"}
    final = strict["series_high"]["qualifying_distinct_home_or_original_user_network"]
    backcast = [r for r in parent_rows("high_by_year") if r["scope"] == "portable" and r["prior_scope_annual_retention"] == "0.92"]
    path = []
    for keep in (.85, .92, .97):
        prior = 0
        for parent, fraction in zip(backcast, (.038, .24, .59, 1), strict=True):
            ceiling = int(parent["original_homes_qualifying"])
            current = round(fraction * final)
            assert current <= ceiling
            path.append({"year": parent["year"], "annual_retention": keep, "e004_homes_with_cross_maker_portability": ceiling,
                         "early_strict_homes_required": current,
                         "annual_new_early_qualified_or_reapproved": ceil((current - prior * keep ** 2) / (1 + keep))})
            prior = current
    venues = []
    for scenario, weekly, weeks, sessions_per_seat in (
        ("sparse_visits", .36, 40, 12), ("reference", .70, 46, 18), ("busy_venues", 1.20, 48, 25),
    ):
        h = strict["series_high"]["active_portable_holders_in_those_networks"]
        usage = ceil(h * weekly * weeks)
        seats = ceil(usage / (weeks * sessions_per_seat))
        for seats_per_site in (8, 20, 40):
            venues.append({"sensitivity": scenario, "unique_holders_with_strict_guest_access": h,
                           "strict_uses_per_eligible_holder_week": weekly, "active_weeks_per_year": weeks,
                           "annual_nonhome_strict_guest_uses": usage, "tested_uses_per_seat_week": sessions_per_seat,
                           "venues_with_strict_seats": ceil(seats / seats_per_site),
                           "active_strict_seats_per_venue": seats_per_site, "total_strict_venue_seats_required": seats})
    return path, venues


def admit_sales(key, offer, case, opening, plans):
    board = P["physical_controller"] if key == "retention_resistant_controller_retrofit" else None
    active_us = active_export = 0
    added_slots = 0
    for year, (requested_us, requested_export) in enumerate(zip(*plans, strict=True), opening):
        ready = year >= case["physical_ready"]
        previous_active = active_us + active_export
        active_us, active_export = (round(x * (1 - case["churn"])) for x in (active_us, active_export))
        boarding = spares = new_slots = 0
        cap = requested_us + requested_export
        if board:
            starts = board["qualified_board_starts" if ready else "ordinary_board_starts"]
            boarding = floor(starts * case["board_yield"])
            spares = ceil(board["replacement_share_of_previous_active"] * previous_active)
            site_limit = board["qualified_site_intake" if ready else "ordinary_site_intake"]
            cap = min(max(0, boarding - spares), site_limit)
        new_us = min(requested_us, cap, offer["us_sam"] - active_us)
        new_export = min(requested_export, cap - new_us, offer["export_sam"] - active_export)
        if board and ready:
            new_slots = max(0, new_us + new_export + spares - board["ordinary_site_intake"] - added_slots)
            added_slots += new_slots
        active_us += new_us
        active_export += new_export
        yield {"year": year, "ready_for_verified_physical_automation": ready,
               "requested_us_new": requested_us, "requested_export_new": requested_export, "delivered_us_new": new_us,
               "delivered_export_new": new_export, "approved_post_yield_boards": boarding,
               "boards_reserved_for_current_installations": spares, "additional_calibrated_annual_slots": new_slots}


def cash_with_physical_cost(key, offer, case, opening, delivery):
    selected = P["physical_controller"] if key == "retention_resistant_controller_retrofit" else None
    cost_weight = case["cost_multiplier"]
    sales = simulate({**P, "first_year": opening}, offer, case, [r["delivered_us_new"] for r in delivery],
                     [r["delivered_export_new"] for r in delivery])
    cash = discounted = -offer["initial_investment"] * cost_weight
    peak = -cash
    previous_board_wc = 0
    for row, d in zip(sales, delivery, strict=True):
        units = d["delivered_us_new"] + d["delivered_export_new"]
        automated = d["ready_for_verified_physical_automation"]
        equipment_sales = board_cost = tooling = 0
        if selected:
            billable_boards = d["delivered_us_new"] + offer["export_price_fraction"] * d["delivered_export_new"]
            equipment_sales = selected["sale_price"] * case["price_multiplier"] * billable_boards
            handled = units + d["boards_reserved_for_current_installations"]
            assert handled <= d["approved_post_yield_boards"]
            labor = selected["qualified_physical_work" if automated else "ordinary_labor_and_calibration"]
            board_cost = handled * (selected["raw_material"] / case["board_yield"] + labor + selected["logistics_and_returns"]) * cost_weight
            tooling = d["additional_calibrated_annual_slots"] * selected["tooling_cost_per_added_annual_slot"] * cost_weight
        conventional_intake = 0 if automated else units * offer["conventional_intake"] * cost_weight
        automated_intake = units * offer["conventional_intake"] * .25 * cost_weight if automated else 0
        new_board_wc = P["working_capital_fraction_of_revenue"] * equipment_sales
        flow = (row["cash_flow_before_tax_debt"] + equipment_sales - board_cost - tooling - conventional_intake
                - automated_intake - (new_board_wc - previous_board_wc))
        previous_board_wc = new_board_wc
        cash += flow
        discounted += flow / (1 + P["discount_rate"]) ** row["operating_year"]
        peak = max(peak, -cash)
        yield {**row, "equipment_sale_receipts": round(equipment_sales), "controller_and_warranty_cash": round(board_cost),
               "physical_ramp_tooling_cash": round(tooling), "conventional_physical_intake_cash": round(conventional_intake),
               "qualified_automated_physical_intake_cash": round(automated_intake),
               "ending_working_capital": row["ending_working_capital"] + round(new_board_wc),
               "cash_flow_before_tax_debt": round(flow), "cumulative_cash_including_year_zero": round(cash),
               "peak_cash_deficit": round(peak), "npv_including_year_zero": round(discounted)}


def finance():
    annual, summary, capacity, market = [], [], [], []
    for key, offer in P["offers"].items():
        terms = ("unit", "us_tam", "us_sam", "export_sam", "annual_us_fee", "annual_account_cost", "acquisition_and_onboarding_cost")
        market.append({"offer": key, **{k: offer[k] for k in terms},
                       "estimated_full_us_tam_annual_list_spending": offer["us_tam"] * offer["annual_us_fee"],
                       "controller_equipment_purchase_at_us_list": P["physical_controller"]["sale_price"]
                       if key == "retention_resistant_controller_retrofit" else 0})
        for label, case in P["cases"].items():
            opening = offer["launch"] + case["delay"]
            years_to_2036 = TARGET - opening + 1
            target = offer["high_target"] if label == "series_high" else None
            plans = plan_account_sales(offer, case, years_to_2036, active_target=target)
            delivery = list(admit_sales(key, offer, case, opening, plans))
            cash = list(cash_with_physical_cost(key, offer, case, opening, delivery))
            identity = {"offer": key, "case": label}
            annual.extend({**identity, **row} for row in cash)
            capacity.extend({**identity, **row} for row in delivery)
            target_row = cash[years_to_2036 - 1]
            total_receipts = sum(target_row[k] for k in ("revenue_us", "revenue_non_us", "equipment_sale_receipts"))
            total_costs = sum(target_row[k] for k in ("variable_cash_cost", "fixed_cash_opex", "ongoing_cash_capex",
                                                     "controller_and_warranty_cash", "physical_ramp_tooling_cash",
                                                     "conventional_physical_intake_cash", "qualified_automated_physical_intake_cash"))
            summary.append({**identity, "modeled_paid_start": opening, "u_s_active_units_2036": target_row["us_active_end"],
                            "export_active_units_2036": target_row["non_us_active_end"], "worldwide_receipts_2036": total_receipts,
                            "worldwide_opex_capex_2036": total_costs, "worldwide_net_cash_2036": target_row["cash_flow_before_tax_debt"],
                            "peak_cash_required": cash[-1]["peak_cash_deficit"], "ten_year_npv": cash[-1]["npv_including_year_zero"],
                            "series_high_offer_target": target or "",
                            "unmet_paid_unit_target": max(0, target - target_row["us_active_end"]) if target else ""})
    return {"annual_cash": annual, "cash_summary": summary, "hardware_output_and_tooling": capacity, "market_terms": market}


def coverage(accounts, adoption_rows, venues):
    national = next(r["qualifying_distinct_home_or_original_user_network"] for r in adoption_rows
                    if r["case"] == "series_high" and r["scope"] == "strict_departure")
    site_need = next(r for r in venues if r["sensitivity"] == "reference" and r["active_strict_seats_per_venue"] == 20)
    supply = []
    for account in accounts:
        if account["case"] != "series_high":
            continue
        o = P["offers"][account["offer"]]
        if o["counted_unit"] not in ("home", "venue"):
            continue
        active = account["u_s_active_units_2036"]
        verified = floor(active * o["strict_fraction"] / o["items_per_qualified_unit"])
        supply.append({"offer": account["offer"], "denominator": o["counted_unit"], "paid_us_2036": active,
                       "verified_fraction": o["strict_fraction"], "paid_items_per_distinct_qualified_unit": o["items_per_qualified_unit"],
                       "modeled_unique_qualified_us_units_before_other_provider_overlap": verified})
    totals = []
    home_counts = sorted([s["modeled_unique_qualified_us_units_before_other_provider_overlap"] for s in supply if s["denominator"] == "home"], reverse=True)
    for overlap in (0, .20, .40):
        supplied = home_counts[0] + round(sum(home_counts[1:]) * (1 - overlap))
        totals.append({"denominator": "home", "approved_provider_overlap_with_largest": overlap, "national_high_required": national,
                       "served_by_proposed_offers": supplied, "gap_for_other_equipment_or_funders": national - supplied})
    served = sum(s["modeled_unique_qualified_us_units_before_other_provider_overlap"] for s in supply if s["denominator"] == "venue")
    total_sites = site_need["venues_with_strict_seats"]
    totals.append({"denominator": "venue", "approved_provider_overlap_with_largest": "",
                   "national_high_required": total_sites, "served_by_proposed_offers": served,
                   "gap_for_other_equipment_or_funders": total_sites - served})
    return supply, totals


def sponsored(path, venue):
    reference = next(r for r in path if r["year"] == "2036" and r["annual_retention"] == .92)
    sites = next(r["venues_with_strict_seats"] for r in venue if r["sensitivity"] == "reference" and r["active_strict_seats_per_venue"] == 20)
    h = reference["early_strict_homes_required"]
    additions = reference["annual_new_early_qualified_or_reapproved"]
    for signup, family, site in ((3, 1.5, 420), (8, 3.5, 950), (21, 8.5, 1960)):
        yield {"qualifying_distinct_homes": h, "qualified_new_or_reconfirmed_homes": additions, "independent_supported_sites": sites,
               "configuration_cash_per_new_home": signup, "annual_support_per_occupied_home": family, "annual_venue_assurance_per_site": site,
               "2036_program_outlay_excluding_hardware_real_2026": round(signup * additions + family * h + site * sites)}


def estimates():
    cooling = []
    for start in (-3, 3, 5):
        for tau in (2, 5, 10):
            after = start * exp(-5 / tau)
            cooling.append({"starting_surface_departure_from_neutral_c": start, "modeled_exponential_time_constant_minutes": tau,
                            "time_until_absolute_half_degree_minutes": round(tau * log(abs(start) / .5), 6),
                            "surface_deviation_from_neutral_at_five_minutes_c": round(after, 6), "within_half_degree": abs(after) <= .5})
    errors = []
    for total, cluster_size, corr in ((120, 1, 0), (300, 1, 0), (600, 1, 0), (168, 7, .15), (600, 6, .25)):
        effective = total / (1 + (cluster_size - 1) * corr)
        errors.append({"original_test_events": total, "illustrative_homogeneous_cluster_size": cluster_size,
                       "illustrative_within_cluster_correlation": corr, "effective_sample_size_sensitivity": round(effective, 6),
                       "zero_failure_one_sided_95_rate_upper_exact_if_independent": round(1 - .05 ** (1 / total), 9),
                       "approximate_upper_using_cluster_effective_count": round(1 - .05 ** (1 / effective), 9)})
    study = []
    for item, units, rate in (
        ("paid offers, instruments and original fit approval", 2, 430_000),
        ("original paid household recruitment, visits and support", 48, 14_900),
        ("controlled independent venue integration", 8, 128_500),
        ("authorized and denied field activity, observers and calibration", 624, 1320),
        ("versioned audit, storage and recovery classes", 72, 16_800),
        ("power failure, boot and physical neutral testing", 4, 244_000),
        ("legal/operational governance and disclosure", 1, 625_000),
    ):
        study.append({"independent_work": item, "planning_units": units, "cost_per_unit_real_2026": rate, "total_cost_real_2026": units * rate})
    return {"thermal_neutral_decay": cooling, "zero_failure_bounds": errors, "independent_study_cost": study}


def comparison():
    choices = (
        ("temporary_local_passes_when_strict_guest_fails", False, 24, False, True),
        ("prefer_strict_guest_when_both_pass", True, 22, False, True),
        ("local_privacy_also_fails", False, 24, True, True),
        ("local_uses_shared_number_with_wrong_fit", False, 21, False, False),
        ("local_misses_original_setting_deadline", False, 36, False, True),
    )
    for name, strict_guest, local_seconds, usable_copy_received, physical_equivalence in choices:
        just_local = local_seconds <= 30 and not usable_copy_received and physical_equivalence
        yield {"case": name, "original_independent_portable_product_scope": True,
               "strict_guest_path_qualified": strict_guest, "local_time_since_first_guest_action_s": local_seconds,
               "local_comparator_audited_recoverable_guest_data": usable_copy_received,
               "local_original_two_fit_and_thermal_outcomes_match": physical_equivalence,
               "ordered_local_wins_after_strict_guest_path_fails": not strict_guest and just_local}


def main():
    r = list(adoption())
    path, venue = scale(r)
    financial = finance()
    providers, gaps = coverage(financial["cash_summary"], r, venue)
    outputs = {"forecast": list(forecast()), "household_adoption": r, "high_backcast": path, "strict_venue_backcast": venue,
               "direct_departure_checks": list(departure.fixtures()), "ordered_manual_comparison": list(comparison()),
               "provider_qualified_supply": providers, "high_provider_shortfall": gaps, "sponsored_network_budget": list(sponsored(path, venue)),
               **field.fixtures(), **estimates(), **financial}
    for name, rows in outputs.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
