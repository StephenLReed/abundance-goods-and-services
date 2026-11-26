"""Reproducible bridge duty, matched-clock and shore workload sizing."""

from itertools import product
from math import comb, isclose
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/remote-yacht-bridge")


def replay():
    for line in (SOURCE / "RB00-scenarios-replay.txt").read_text().splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            track = line.lower()
        elif "Given E-037 before 2031" in line:
            with_ai, without_ai = (float(v) for v in re.findall(r"([0-9.]+)%", line))
            yield {"report_track": track, "endpoint": "Main given verified E-037 before 2031", "original_probability": with_ai}
            yield {"report_track": track, "endpoint": "Main without verified E-037 before 2031", "original_probability": without_ai}
        elif ": " in line and "%" in line:
            label, value = line.strip().rsplit(": ", 1)
            yield {"report_track": track, "endpoint": label, "original_probability": float(value.rstrip("%."))}


def raw_motion():
    for speed, delay in product((4, 12, 16), (0.25, 2, 15, 60)):
        yield {"speed_knots": speed, "delay_seconds": delay,
               "distance_advanced_before_reaction_m": round(speed * 1852 / 3600 * delay, 2)}


def link():
    for shared in (0, 0.0005, 0.002, 0.01):
        joint = shared + (1 - shared) * 0.005 * 0.002
        yield {"path_one_conditional_unavailable": 0.005, "path_two_conditional_unavailable": 0.002,
               "common_cause_fraction": shared, "joint_unavailable_pct": round(100 * joint, 6),
               "equivalent_h_per_year": round(8760 * joint, 4)}


def bandwidth():
    for (label, streams, per_feed, other, buffer) in (
        ("minimum_still_requiring_qualification", 4, 1.4, 1.85, 0.35),
        ("source_reference_6_feeds", 6, 2.0, 2.2, 0.40),
        ("detail_and_reserve", 8, 3.2, 3.2, 0.50),
    ):
        yield {"configuration": label, "video_feeds": streams, "mbps_each": per_feed, "other_mbps": other,
               "extra_headroom_fraction": buffer, "uplink_mbps": round((streams * per_feed + other) * (1 + buffer), 3)}


def passage_modes():
    conditions = (
        ("local_pilot_required_each_end", 23, 23, 0, 0, 5),
        ("shore_command_in_port_only_brief_local_occupation", 8, 8, 2, 2, 5),
        ("unoccupied_bridge_and_ends_procedures_remain_ashore", 0, 0, 0, 0, 0),
        ("outage_with_changed_authority_and_verified_local_occupation", 8, 8, 2, 2, 24),
    )
    for distance, (label, start, end, hold_in_window, visit, fallback) in product((50, 90, 150, 300), conditions):
        underway_hours_proxy = distance / 16
        clock = underway_hours_proxy * 60
        not_credited = start + end + hold_in_window + visit + fallback
        credit = max(0, clock - not_credited)
        yield {
            "distance_nm": distance, "scenario": label, "speed_assumption_knots": 16,
            "elapsed_release_to_secure_minutes_assumption": round(clock, 3),
            "departure_local_port_minutes": start, "arrival_local_port_minutes": end,
            "additional_local_holding_minutes": hold_in_window, "incidental_entry_minutes": visit,
            "fallback_lost_credited_minutes": fallback, "total_minutes_not_credited": not_credited,
            "maximum_5_percent_noncredited_minutes": round(0.05 * clock, 3),
            "credited_shore_pct": round(credit / clock * 100, 4),
            "main_individual_passage": credit / clock > 0.95 or isclose(credit / clock, 0.95),
            "maximum_1_percent_noncredited_minutes": round(0.01 * clock, 3),
        }


def staffing():
    for ships, seats, common in product((1, 2, 5, 10), (1, 2, 4), (0, 0.002, 0.01)):
        if seats >= ships:
            independent_tail = 0.0
            bound = 0.0
        else:
            p = 0.035
            independent_tail = sum(comb(ships, k) * p**k * (1-p)**(ships-k) for k in range(seats + 1, ships + 1))
            bound = common + (1 - common) * independent_tail
        yield {
            "simultaneously_supervised_ships": ships, "available_tactical_or_immediate_attention_seats": seats,
            "full_time_staff_for_continuous_seats": round(seats * 168 / 40 * 1.22, 3),
            "hypothetical_independent_per_ship_immediate_demand": 0.035,
            "hypothetical_fleetwide_demand_fraction": common,
            "shortfall_probability_independence_only": round(independent_tail, 8),
            "shortfall_probability_with_common_case": round(bound, 8),
        }


def fleet():
    for owner, length in (("Vance", 200), ("Chen", 175), ("Reyes", 185), ("Natarajan", 160), ("Okafor", 165)):
        crossing, local = 2, 4
        annual = (crossing * 3400 + local * 150) / 16
        yield {
            "owner_group": owner, "series_hull_length_m": length, "empty_crossing_movements": crossing,
            "empty_short_movements": local, "reference_annual_transit_hours": round(annual, 3),
            "series_watch_target_hours_entire_transit": round(annual, 3),
            "illustrative_watch_hours_at_0_98_for_perturbation": round(annual * 0.98, 3),
            "illustrative_route_pairs_independently_released": 2,
            "guest_passages_required_by_canon": 0,
        }
