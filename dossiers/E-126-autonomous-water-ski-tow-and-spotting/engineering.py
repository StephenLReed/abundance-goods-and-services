"""Initial system-sizing comparisons for towing and aerial observation."""

from itertools import product
from math import ceil
from pathlib import Path

SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/autonomous-water-ski-tow")


def motion():
    for speed_kmh, response_delay_s in product((26.5, 30, 45, 55, 58), (0.5, 1, 2, 4)):
        yield {
            "speed_kmh_scenario": speed_kmh, "delay_s": response_delay_s,
            "boat_distance_before_response_m": round(speed_kmh * response_delay_s / 3.6, 3),
        }


def aerial_capacity():
    for (usable, turnaround), spare in product(((18, 25), (25, 8), (20, 14), (15, 18)), (0, 1)):
        base = ceil((usable + turnaround) / usable)
        yield {
            "available_observation_minutes_per_aircraft": usable, "turnaround_and_service_minutes": turnaround,
            "one_aircraft_ideal_coverage_fraction": round(usable / (usable + turnaround), 5),
            "ideal_minimum_to_rotate": base, "physical_reserve_added": spare, "simultaneous_role_and_authority_review_required": True,
        }


def observation_calibration():
    for prior in (0.001, 0.01, 0.05, 0.15):
        true_positive, false_positive = 0.91 * prior, 0.10 * (1 - prior)
        yield {"assumed_positive_event_frequency": prior, "illustrative_detection_fraction": 0.91,
               "illustrative_false_positive_fraction": 0.10,
               "implied_fraction_of_alerts_that_are_true": round(true_positive / (true_positive + false_positive), 6)}


def independent_zero_miss_bound(trials):
    return 1 - 0.05 ** (1 / trials)


def forecast():
    track = ""
    for line in (SOURCE / "WS00-scenarios-replay.txt").read_text().splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            track = line.lower()
            continue
        endpoint, pct = line.strip().rsplit(": ", 1)
        yield {"source_case": track, "endpoint": endpoint, "probability_pct": float(pct.rstrip("%"))}


def evidence_bounds():
    for n in (20, 100, 200, 3000):
        yield {"hypothetical_independent_trials": n, "zero_misses": True,
               "one_sided_95_percent_miss_rate_upper": round(independent_zero_miss_bound(n), 6)}
