"""Source estimates and a separate deliberately conditional series rollout."""

from math import ceil

from operations import LONG_AIRCRAFT, NETWORK_COHORTS, corridor

SOURCE = (
    ("slow", 82.68, 70.46, 28.91, 17.28, 1.406, 4.77, .059, 30.51, .020, .47, .02, 96.67),
    ("central", 93.86, 85.51, 43.03, 26.49, 4.851, 5.94, .569, 49.43, .287, 2.54, .18, 95.21),
    ("rapid", 97.98, 91.60, 62.37, 40.01, 18.839, 7.10, 3.980, 75.78, 2.726, 9.79, .99, 90.51),
)


def forecast():
    columns = ("track timed_any conventional battery nonbattery_electric pilotless door_to_door default_four_pairs "
               "default_one_premium_pair same_service_joint default_if_early_broad_ai default_otherwise surface_four_pairs").split()
    yield from (dict(zip(columns, row, strict=True)) for row in SOURCE)


def reach():
    for case, ordinary, fast, efast, autonomy, majority, markets, riders in (
        ("base", 38, 8, 0, 0, 0, 0, 52000),
        ("central", 106, 21, 4, 0, 1, 0, 198000),
        ("series_high", 174, 36, 21, 36, 120, 60, 0),
    ):
        if case == "series_high":
            riders = sum(corridor(count, daily, induced, share, *vehicle, .65, rate)["total_air_boardings_annually"]
                         for _, count, daily, induced, share, vehicle, rate in NETWORK_COHORTS)
        yield {
            "case": case, "us_ordinary_air_pairs_requiring_multi_mode_audit": ordinary,
            "independently_timed_150_to_170_km_approved_pairs": fast, "timed_battery_pairs": efast,
            "timed_pilotless_any_energy_pairs": autonomy, "majority_air_eligible_pairs": majority,
            "independent_markets_with_two_majority_pairs": markets, "modeled_air_boardings_for_coverage_scenario": riders,
        }


def rollout():
    prior = 0
    for year, batch, e113_end, e114_short, e114_long, released in (
        (2029, (0, 0, 0), 0, 0, 0, 0),
        (2030, (0, 0, 0), 12, 0, 0, 0),
        (2031, (1, 1, 0), 35, 9, 0, 2),
        (2032, (4, 3, 3), 105, 55, 38, 12),
        (2033, (11, 8, 7), 240, 170, 96, 38),
        (2034, (23, 15, 14), 460, 330, 180, 91),
        (2035, (35, 26, 24), 850, 755, 405, 336),
        (2036, (48, 36, 36), 1200, 765, 440, 360),
    ):
        short_required = long_required = trips = riders = funded = 0
        for pairs, (_, _, demand, induced, share, vehicle, price) in zip(batch, NETWORK_COHORTS, strict=True):
            item = corridor(pairs, demand, induced, share, *vehicle, .65, price)
            trips += item["total_eligible_person_journeys_annually"]
            riders += item["total_air_boardings_annually"]
            funded += item["annual_fare_free_procurement_cost"]
            if vehicle == LONG_AIRCRAFT:
                long_required += item["assigned_aircraft_all_pairs"]
            else:
                short_required += item["assigned_aircraft_all_pairs"]
        assert e114_short <= e113_end
        yield {
            "year": year, "majority_pairs_at_target_capacity": sum(batch), "candidate_independent_two_pair_markets": sum(batch)//2,
            "e113_short_tail_ceiling_at_year_end": e113_end, "allocated_short_tails": e114_short,
            "minimum_short_tails": short_required, "short_tail_gap": max(0, short_required-e114_short),
            "separately_qualified_long_tails": e114_long, "minimum_long_tails": long_required,
            "long_tail_gap": max(0, long_required-e114_long),
            "net_long_tail_additions": max(0, e114_long-prior),
            "gross_long_starts_at_955_yield_and_four_percent_attrition": ceil(max(0, e114_long-prior*.96)/.955),
            "released_sites_including_diversions_and_ordinary_routes_outside_majority_panel": released,
            "possible_eligible_annual_journeys_at_full_year_service": trips,
            "target_annual_air_boardings_at_full_year_service": riders,
            "public_ride_procurement_at_full_year_service": funded,
        }
        prior = e114_long
