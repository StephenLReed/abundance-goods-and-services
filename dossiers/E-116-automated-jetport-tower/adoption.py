"""Approved E-116 track and explicitly conditional 2036 planning counts."""

APPROVED = (
    ("slow", 21.93, 4.06, 1.55, .654, .175, 51.68, 41.82, 3.97, 1.70, 3.13, .44, 1.25),
    ("central", 34.47, 11.10, 6.07, 3.649, .587, 60.83, 30.57, 3.05, 1.31, 11.65, 2.07, 5.66),
    ("rapid", 53.69, 28.60, 21.82, 18.125, 1.158, 59.89, 18.10, 1.91, .82, 37.04, 8.39, 23.23),
)


def forecast():
    headers = ("approved_track representative_authorized_scope authority_machine recurrence_machine primary_onsite "
               "ordered_no_onsite ordered_human_digital ordered_non_towered ordered_conventional ordered_other "
               "primary_conditional_early_broad_ai primary_conditional_otherwise primary_among_ordered_machine_and_human").split()
    yield from (dict(zip(headers, row, strict=True)) for row in APPROVED)


def deployment():
    for case, private_screen, staffed, untowered, machine, no_local, regions in (
        ("base", 138, 4, 29, 0, 0, 8),
        ("central", 207, 15, 60, 0, 0, 19),
        ("series_high", 319, 128, 104, 96, 6, 24),
    ):
        yield {
            "case": case, "observed_private_owned_with_runway_proxy_only": private_screen,
            "runway_threshold_ft_for_observed_screen": {"base": 5000, "central": 4500, "series_high": 4000}[case],
            "additional_new_or_privately_operated_candidate_sites_by_2036": 40 if case == "series_high" else 0,
            "human_digital_rule_sites_with_named_users": staffed,
            "ordinary_non_towered_with_enhanced_coordination": untowered,
            "supervised_machine_sites_by_end_2036": machine, "alternative_no_local_attendant": no_local,
            "network_regions_or_local_operators_with_actual_service": regions,
        }


def traffic():
    for y, total, air in ((2022,49937,49432),(2023,52101,51561),(2024,50956,50000),(2025,50992,50098)):
        yield {"year": y, "all_airport_movements": total, "air_transport_movements": air,
               "observed_architecture": "digital visual with qualified remote humans"}
