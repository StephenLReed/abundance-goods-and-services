"""Rota geography and certified use, with matched allocation-policy comparisons."""

from collections import Counter
from math import ceil, floor
from random import Random
from statistics import median


def inherited(definitions):
    cases = {}
    for name, config in definitions.items():
        cases[name] = {**cases.get(config.get("inherit"), {}), **config}
    return cases


def category_capacity(case):
    if "target_fulfilled" in case:
        return {
            key: ceil(target / rate)
            for (key, target), rate in zip(case["target_fulfilled"].items(), case["fulfill_rates"], strict=True)
        }
    return case["classes"]


def coverage(settings, residents):
    region, capacities, decisions = [], [], []
    population = sum(residents.values())
    for name, case in inherited(settings["cases"]).items():
        distinct_geography = []
        non_outdoor = any(not settings["categories"][key]["outdoor"] for key in category_capacity(case))
        for i, ((venue_area, n), rate) in enumerate(zip(residents.items(), settings["division_rates"][case["geo"]], strict=True)):
            assisted = n * rate
            low, up = floor(assisted * case.get("reach_lower_factor", 1.0)), min(n, ceil(assisted * case.get("reach_upper_factor", 1.0)))
            areas = {
                "case": name, "division_or_territory": venue_area, "territory": i >= 9,
                "original_resident_citizens": n, "at_least_one_point_eligible_reachable_120min": round(assisted),
                "at_least_one_lower": low, "at_least_one_upper": up,
                "point_two_categories": round(assisted * (.68 if non_outdoor else .47)),
                "point_at_least_one_non_outdoor": round(assisted * .59) if non_outdoor else 0,
            }
            region.append(areas)
            distinct_geography.append(areas)
        relevant = []
        regional_markets = case.get("governed_regional_markets", 0)
        for (key, inventory), fill in zip(category_capacity(case).items(), case["fulfill_rates"], strict=True):
            placed = floor(inventory * fill + 1e-8)
            actual = floor(placed * case.get("verified_record_fraction", 1.0))
            possible = floor(placed * case.get("uncertain_fulfillment_upper_fraction", case.get("verified_record_fraction", 1.0)))
            available_p1, available_p2 = floor(.13 * inventory), floor(.16 * inventory)
            raw_1, raw_2 = floor(available_p1 * 2.05), floor(available_p2 * 1.72)
            if case.get("false_demand_only"):
                p1, p2 = floor(available_p1 * .96), floor(available_p2 * .98)
            else:
                p1, p2 = floor(available_p1 * 1.54), floor(available_p2 * 1.38)
            second_market = floor(actual * .39) if regional_markets >= 2 and case.get("second_market_verified_use", True) else 0
            observed = {
                "case": name, "asset_class": key,
                "party_operating_capacity": "single_shared_operator" if case.get("shared_operating_party") else settings["categories"][key]["operator"],
                "outside_outdoor_recreation": not settings["categories"][key]["outdoor"],
                "signed_public_slots_released": inventory,
                "illustrative_awards_before_checkin": floor(inventory * .96),
                "independently_fulfilled_lower": actual, "independently_fulfilled_upper": possible,
                "first_peak_released": available_p1, "first_peak_raw_requests": raw_1, "first_peak_eligible_distinct_demand": p1,
                "second_peak_released": available_p2, "second_peak_raw_requests": raw_2, "second_peak_eligible_distinct_demand": p2,
                "documented_scarcity_both_peak_windows": p1 > available_p1 and p2 > available_p2,
                "verified_use_governed_market_one": actual - second_market if regional_markets >= 1 else 0,
                "verified_use_governed_market_two": second_market,
            }
            capacities.append(observed)
            relevant.append(observed)
        no_money_priority = not (case.get("price_changes_priority") or case.get("permits_paid_transfer"))
        rules = case["charter"] and no_money_priority
        low_geo = sum(x["at_least_one_lower"] for x in distinct_geography) / population
        high_geo = sum(x["at_least_one_upper"] for x in distinct_geography) / population
        protected = [r for r in distinct_geography if not r["territory"]]
        region_low = sum(r["at_least_one_lower"] >= .25 * r["original_resident_citizens"] for r in protected)
        region_high = sum(r["at_least_one_upper"] >= .25 * r["original_resident_citizens"] for r in protected)

        def kinds(confirmed, cutoff, outdoor_only=False):
            return [
                r for r in relevant if r[confirmed] >= cutoff and r["documented_scarcity_both_peak_windows"]
                and (not outdoor_only or not r["outside_outdoor_recreation"])
            ]

        def national(geo, counties, field, limit, outdoor=False):
            sufficient = kinds(field, 10_000, outdoor)
            return (
                rules and geo >= .50 and counties >= 6 and len({r["party_operating_capacity"] for r in sufficient}) >= 3
                and sum(r[field] for r in sufficient) >= limit
                and (outdoor or any(r["outside_outdoor_recreation"] for r in sufficient))
            )

        verified = national(low_geo, region_low, "independently_fulfilled_lower", 250_000)
        potential = national(high_geo, region_high, "independently_fulfilled_upper", 250_000)
        outside = national(low_geo, region_low, "independently_fulfilled_lower", 250_000, outdoor=True)
        small_classes = kinds("independently_fulfilled_lower", 1_000)
        two_market_use = all(sum(r[f"verified_use_governed_market_{market}"] for r in small_classes) > 0 for market in ("one", "two"))
        integrated = (rules and regional_markets >= 2 and two_market_use and sum(r["independently_fulfilled_lower"] for r in small_classes) >= 25_000
                      and len({r["party_operating_capacity"] for r in small_classes}) >= 3
                      and any(r["outside_outdoor_recreation"] for r in small_classes))
        branch = ("national_mixed" if verified else "national_mixed_unresolved" if potential else
                  "national_outdoor" if outside else "regional" if integrated else "fragmented")
        decisions.append({
            "case": name, "same_enforced_charter": case["charter"], "neither_paid_priority_nor_sale": no_money_priority,
            "user_fee_if_any": case["fee"], "national_reach_lower": round(low_geo, 8), "national_reach_upper": round(high_geo, 8),
            "divisions_clearing_25_lower": region_low, "divisions_clearing_25_upper": region_high,
            "total_population_reach_two_categories_point": round(sum(r["point_two_categories"] for r in distinct_geography) / population, 8),
            "total_population_reach_non_outdoor_point": round(sum(r["point_at_least_one_non_outdoor"] for r in distinct_geography) / population, 8),
            "signed_public_slots_total": sum(r["signed_public_slots_released"] for r in relevant),
            "lower_verified_total_fulfilled": sum(r["independently_fulfilled_lower"] for r in relevant),
            "upper_verifiable_total_fulfilled": sum(r["independently_fulfilled_upper"] for r in relevant),
            "no_charge_variant": verified and case["fee"] == 0,
            "variant_100000": national(low_geo, region_low, "independently_fulfilled_lower", 100_000),
            "variant_500000": national(low_geo, region_low, "independently_fulfilled_lower", 500_000),
            "bounded_region_market_sites_fixture": regional_markets, "verified_use_in_both_representative_markets": two_market_use,
            "regional_comparator_verified": integrated,
            "top_scored_branch": branch,
        })
    return region, capacities, decisions


def matched_allocation(config):
    pool = range(config["households"])
    rounds = config["rounds"]
    available = config["slots_per_round"]
    for policy in ("first_come", "lottery", "rotation_then_lottery", "assisted_need_weighted"):
        awarded, fulfilled, waits = Counter(), Counter(), {}
        initial_no_show = promoted = additional = 0
        eligible_need = {i for i in pool if i % 4 == 0}
        inflexible = {i for i in pool if i % 3 == 0}
        for month in range(1, rounds + 1):
            rng = Random(574021 + month)
            random_key = {i: rng.random() for i in pool}
            app_delay = {i: rng.random() + (0.6 if i in inflexible else 0) for i in pool}
            show_key = {i: rng.random() for i in pool}
            recovery_key = {i: rng.random() for i in pool}
            refill_key = {i: rng.random() for i in pool}
            if policy == "first_come":
                order = sorted(pool, key=app_delay.get)
            elif policy == "lottery":
                order = sorted(pool, key=random_key.get)
            elif policy == "rotation_then_lottery":
                order = sorted(pool, key=lambda i: (fulfilled[i], random_key[i]))
            else:
                order = sorted(pool, key=lambda i: (fulfilled[i], random_key[i] / (1.5 if i in eligible_need else 1)))
            winners, following = order[:available], iter(order[available:])
            for i in winners:
                awarded[i] += 1
                if show_key[i] < (.77 if i in inflexible else .85):
                    fulfilled[i] += 1
                    waits.setdefault(i, month)
                    continue
                initial_no_show += 1
                if recovery_key[i] < config["early_recovery_share"]:
                    later = next(following)
                    promoted += 1
                    awarded[later] += 1
                    if refill_key[later] < config["ready_refill_show_rate"]:
                        fulfilled[later] += 1
                        waits.setdefault(later, month)
                        additional += 1
        taken = sum(fulfilled.values())
        repeated = sum(max(0, count-1) for count in fulfilled.values())
        yield {
            "policy": policy, "unique_initial_eligible": len(pool), "unique_supply_slots": rounds*available,
            "award_events_including_reissues": sum(awarded.values()), "fulfillments": taken,
            "qualifying_unique_households": len(waits),
            "first_use_by_end_share": round(len(waits)/len(pool), 5),
            "median_round_to_first_use_among_successes": median(waits.values()),
            "repeat_uses_above_first": repeated, "initial_award_nonuse": initial_no_show,
            "early_releases_reoffered": promoted, "reoffered_slots_fulfilled": additional,
            "needs_first_use_share": round(len(eligible_need & waits.keys())/len(eligible_need), 5),
            "inflexible_first_use_share": round(len(inflexible & waits.keys())/len(inflexible), 5),
            "ideal_lottery_at_least_one_award_no_no_shows": round(1 - (1-available/len(pool)) ** rounds, 6),
            "ideal_rotation_awarded_no_no_shows": min(len(pool), rounds*available),
        }


def reservation_fixtures():
    cases = [
        ("ordinary_unchanged", "R1", "R1-original", "ordinary_issued", 0, True, True, "none"),
        ("returned_and_reissued", "R2", "R2-cancelled", "queue_return", 0, True, False, "none"),
        ("replacement_checks_in", "R2", "R2-reissue", "queue_return", 0, True, True, "none"),
        ("amendment_same_reservation", "R2", "R2-reissue", "queue_return", 0, True, True, "none"),
        ("allowed_gift", "R3", "R3-gift", "designated_gift", 0, True, True, "verified_no_consideration"),
        ("allowed_equivalent_swap", "R4", "R4-swap", "equivalent_swap", 0, True, True, "verified_equivalent"),
        ("unequal_swap", "R5", "R5-request", "equivalent_swap", 0, True, False, "changed_slot_class"),
        ("declined_paid_advance", "R6", "R6-request", "priority_update", 45, True, False, "payment_for_rank"),
        ("declined_paid_sale", "R7", "R7-request", "designated_gift", 37, True, False, "payment_for_transfer"),
        ("evidence_pending_private_exchange", "R8", "R8-claim", "outside_claim", 0, False, False, "unresolved"),
        ("reserve_never_released", "R9", "R9-not-released", "privately_held", 0, True, False, "none")
    ]
    counted = set()
    for name, root, receipt, action, consideration, legal, attended, classification in cases:
        authorize = (legal and consideration == 0 and
                     action not in ("priority_update", "privately_held") and classification != "changed_slot_class")
        extra = authorize and attended and root not in counted
        if extra:
            counted.add(root)
        yield {
            "case": name, "original_slot_id": root, "operator_receipt_id": receipt, "transfer_path": action,
            "consideration_dollars": consideration, "observed_checkin": attended, "evidence_class": classification,
            "legitimate_process": authorize, "new_unique_fulfilled_reservation": extra,
        }


def geographic_fixtures():
    examples = [
        ("accessible_ground_link_day_route", 116, True, "phone", True, True, True),
        ("too_far_in_ordinary_traffic", 121, True, "web", True, True, True),
        ("ordinary_120_minute_boundary", 120, True, "web", True, True, True),
        ("missing_rural_booking_route", 90, True, "none", True, False, True),
        ("inaccessible_last_mile", 55, True, "assisted", False, True, True),
        ("minor_with_authorized_guardian", 101, True, "assisted", True, True, True),
        ("requires_guardian_not_available", 101, True, "assisted", True, True, False),
        ("site_exists_without_committed_inventory", 42, False, "web", True, True, True),
    ]
    for name, minutes, participating, channel, access, operational, eligible in examples:
        yield {
            "fixture": name, "ordinary_door_to_door_ground_minutes": minutes,
            "participating_venue_with_slots": participating, "claimed_booking_route": channel,
            "accessible_route": access, "booking_route_works": operational, "effective_eligibility": eligible,
            "counts_as_geographic_reach": minutes <= 120 and participating and access and operational and eligible,
        }
