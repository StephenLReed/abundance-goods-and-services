"""Preserve the approved forecast and separate it from launch volumes and fiction."""

from math import ceil

from operations import UTILIZATION, leg_rate

# Values are percentages from the approved AT00 scenario replay, ordered by its stage funnel.
FORECAST = {
    "slow": (41.56, 8.71, 2.73, 1.680, .568, .530, .686, 56.75, 16.86, 21.85, 2.87),
    "central": (56.23, 19.84, 9.52, 7.117, 2.702, 2.474, 3.166, 68.84, 10.01, 12.43, 1.61),
    "rapid": (70.21, 39.17, 27.59, 24.703, 10.455, 9.433, 11.933, 64.52, 4.57, 5.51, .70),
}


def forecast():
    columns = ("representative_test design_approval operating_authority exact_1000 onboard_tactical second_metro "
               "exact_10000 ordered_piloted_electric ordered_piloted_hybrid ordered_piloted_helicopter other").split()
    for case, values in FORECAST.items():
        yield {"approved_track": case, **dict(zip(columns, values, strict=True))}


def reach():
    for case, pilotless, piloted, markets, sites, effective_tails, use in (
        ("base", 0, 32, 5, 17, 0, "low"),
        ("central", 0, 160, 16, 55, 0, "mature_reference"),
        ("central_conditional_on_ordinary_pilotless_authority", 8, 160, 2, 7, 5, "mature_reference"),
        ("series_high", 1200, 550, 72, 260, 1050, "series_network"),
    ):
        dispatched, paid = leg_rate(UTILIZATION[use])
        yield {
            "case": case, "us_pilotless_tails_end_2036": pilotless, "other_piloted_electric_tails_end_2036": piloted,
            "markets_in_scope": markets, "sites_in_scope": sites,
            "site_and_market_scope": "pilotless" if pilotless else "piloted electric",
            "pilotless_tail_years_exposed_2036": effective_tails,
            "underwritten_pilotless_occupied_legs_if_routes_qualify": round(paid * effective_tails),
            "payer_qualified_leg_proxy": round(paid * effective_tails * (.35 if case == "series_high" else 1)),
            "all_pilotless_legs_including_reposition": round(dispatched * effective_tails),
            "underwritten_pilotless_boardings_2036": round(paid * effective_tails * 5 * UTILIZATION[use][-1]),
        }


def series_backcast():
    use = UTILIZATION["series_network"]
    all_per_tail, paid_per_tail = leg_rate(use)
    prior = 0
    for year, end, exposed, metros, sites, same_type_ordinary, local_access_boardings_share in (
        (2029, 0, 0, 0, 0, 0, 0),
        (2030, 12, 5, 2, 8, 12, .10),
        (2031, 35, 22, 5, 18, 35, .16),
        (2032, 105, 65, 11, 39, 105, .25),
        (2033, 240, 165, 20, 73, 240, .35),
        (2034, 460, 345, 33, 122, 460, .45),
        (2035, 850, 630, 52, 188, 850, .55),
        (2036, 1200, 1050, 72, 260, 1200, .65),
    ):
        dispatched, paid = all_per_tail * exposed, paid_per_tail * exposed
        boardings = paid * 5 * use[-1]
        gross = ceil(max(0, end - prior * .96) / .955)
        yield {
            "year": year, "end_us_pilotless_tails": end, "independently_authorized_aircraft_at_end": same_type_ordinary,
            "equivalent_tail_years": exposed, "qualified_independent_metros": metros, "qualified_sites": sites,
            "minimum_gross_us_inputs_with_four_percent_attrition_and_955_yield": gross,
            "dispatched_legs_in_scope": round(dispatched), "conditional_underwritten_unique_legs": round(paid),
            "proxy_legs_with_unaffiliated_passenger_payment": round(paid * (1-local_access_boardings_share)),
            "conditional_boardings_on_paid_legs": round(boardings),
            "all_site_movements_including_empty": round(2 * dispatched),
            "movements_per_active_site_per_open_hour_mean": round(2 * dispatched / (sites * 315 * 12), 2) if sites else 0,
            "funded_baseline_fraction_of_boardings": local_access_boardings_share,
            "funding_if_no_rider_charge_at_180_per_funded_boarding": round(boardings * local_access_boardings_share * 180),
        }
        prior = end
