"""Approved probabilities and 2036 planning volumes with explicit fleet transfer."""

from math import ceil

from operations import series_cluster_economics

APPROVED = (
    ("slow", 18.47, 3.10, .939, .173, .397, 29.40, 33.67, 28.27, 42.52, 29.04, .86, .11, .40),
    ("central", 28.07, 8.22, 3.720, 1.096, 2.353, 43.77, 48.94, 34.16, 45.26, 19.49, 3.59, .60, 2.36),
    ("rapid", 41.80, 19.37, 12.486, 5.631, 11.356, 63.96, 69.31, 40.65, 44.56, 9.16, 11.67, 2.52, 11.22),
)


def forecast():
    keys = ("source_track site_program ordinary_authority recurrent_roofs primary_on_demand scheduled "
            "business_only single_estate ordered_at_grade ordered_shared ordered_other "
            "primary_early_broad_ai primary_otherwise roof_share_among_roof_and_shared").split()
    yield from (dict(zip(keys, row, strict=True)) for row in APPROVED)


def reach():
    for case, home, business, at_grade, shared, markets, qualified, asks in (
        ("base", 1, 8, 13, 18, 5, 0, 0),
        ("central", 6, 26, 58, 63, 16, 0, 0),
        ("series_high", 240, 360, 420, 175, 48, 72, 474624),
    ):
        yield {
            "case": case, "rooftops_on_occupied_residences": home, "rooftops_on_businesses": business,
            "ordinary_on_property_grade_pads": at_grade, "ordinary_shared_terminals": shared,
            "independent_markets_across_service": markets, "cluster_pools_ready_on_demand": qualified,
            "certified_five_minute_network_resolves_if_ledger_qualifies": qualified > 0,
            "offered_ready_on_demand_roof_requests_2036": asks,
        }


def series_backcast(e113, e114):
    # Full-year 2036 outcome depends on the last row's opening-year reserves and sites.
    previous_new = previous_roof_available = 0
    modeled = [r for r in series_cluster_economics() if r["scenario"] == "qualified_shared_dispatch"]
    for year, home, business, clusters, separate, shared, markets in (
        (2030, 0, 3, 0, 0, 0, 2), (2031, 4, 15, 4, 6, 7, 4),
        (2032, 16, 49, 12, 22, 19, 8), (2033, 55, 110, 28, 38, 52, 16),
        (2034, 101, 204, 46, 63, 101, 24), (2035, 240, 360, 72, 195, 175, 48),
        (2036, 240, 360, 72, 195, 175, 48),
    ):
        demand = ceil(sum(r["allocated_tail_roster"] for r in modeled) * clusters / 72)
        e113_tails = int(e113[year]["end_us_pilotless_tails"])
        e114_tails = int(e114[year]["allocated_short_tails"])
        shared_limit = e113_tails - e114_tails
        assert shared_limit >= 0
        allocated = min(shared_limit, max(0, demand - separate))
        yield {
            "year": year, "active_residential_roof_sites_target": home, "active_commercial_roof_sites_target": business,
            "ready_on_demand_service_clusters": clusters, "markets": markets, "shared_grade_or_network_terminals": shared,
            "demand_for_protected_roof_roster": demand, "earlier_e113_short_yield_ceiling": e113_tails,
            "excluded_e114_short_assignment_at_same_time": e114_tails, "eligible_e113_residual_before_other_commitments": shared_limit,
            "e113_tails_eligible_for_exclusive_timed_roof_shift": allocated,
            "separate_roof_market_tails_ready": separate, "gross_separate_roof_starts_at_95_yield_and_4_attrition": ceil(
                max(0, separate - previous_new * .96) / .95
            ),
            "known_roof_tail_gap": max(0, demand - allocated - separate),
            "prior_year_total_exclusive_rosters": previous_roof_available,
            "missing_roof_reserves_on_first_day": max(0, demand - previous_roof_available),
        }
        previous_new = separate
        previous_roof_available = allocated + separate
