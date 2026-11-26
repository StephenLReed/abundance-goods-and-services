"""Ground-derived environmental scale, exact binomial checks and archived outcomes."""

from itertools import product
from math import comb


# Filed probability percentages, to the displayed precision.
FORECAST = (
    ("constrained", .396288, .039629, .008718, .003836, .001458, .000117, .000103,
     .001035, .000146, .000066, 40.958208, 15.973701, .009125),
    ("central", 4.000752, 1.000188, .450085, .292555, .160905, .030572, .022527,
     .106197, .028963, .019309, 61.710624, 40.111906, .399538),
    ("fast", 20.893600, 10.237864, 7.166505, 5.948199, 4.342185, 1.563187, 1.128968,
     2.648733, 1.259234, 1.128968, 64.209600, 53.936064, 7.450782),
)


def forecast():
    columns = ("scenario", "first_pct", "at_least_two_pct", "three_in_window_pct", "diverse_pct",
               "ordinary_pct", "ten_flights_pct", "two_operators_pct", "dedicated_pct", "shared_pct",
               "at_least_one_patch_pct", "earth_care_once_pct", "matched_earth_care_pct",
               "ordinary_share_of_ordered_pair_pct")
    for row in FORECAST:
        yield dict(zip(columns, row))


def environment():
    for mass, dogs, crew, days in product((10, 20, 30), (1, 2), (4, 8), (1, 3, 5)):
        feed = dogs * 516 * mass**.75 * 1440 * 44.01 / 1e9
        deprived = feed * 410/516  # Experimental comparator; not an operating mode.
        yield dict(kg_per_dog=mass, dogs=dogs, people=crew, days=days,
                   dog_cohort_ground_rest_heat_w=round(dogs * 678 * mass**.64 / 86.4, 3),
                   dog_cohort_ground_fed_co2_kg_day=round(feed, 5),
                   ground_food_deprived_comparator_co2_kg_day=round(deprived, 5),
                   total_nominal_dog_co2_kg=round(feed * days, 5),
                   added_co2_share_of_human_reference_rev1=round(feed / (crew * 1.037), 5),
                   added_co2_share_of_human_reference_rev2=round(feed / (crew * 1.08), 5))


def evidence_size():
    for exposures in (3, 5, 10, 30, 59, 100):
        yield dict(independent_exposures_without_severe_event=exposures,
                   upper_95pct_bound_per_exposure=round(1 - .05**(1/exposures), 6))


def scheduling():
    for booked, rate, common in product((3, 4, 5, 6), (.60, .75, .85), (0, .20)):
        tail = sum(comb(booked, k) * rate**k * (1-rate)**(booked-k) for k in range(3, booked+1))
        yield dict(booked_increments=booked, accepted_completion_rate_conditional_on_open_venue=rate,
                   common_venue_loss_rate=common, probability_of_three_or_more=round(tail*(1-common), 6))
