"""Cohort mortality calculations, keeping published and hypothetical rates separate."""

from csv import DictReader
from functools import cache
from math import exp, expm1, inf, log, log1p
from pathlib import Path


@cache
def life_table():
    path = Path(__file__).resolve().parent / "data" / "ssa_birth_cohort_extract.csv"
    with path.open() as stream:
        return {
            (int(row["vintage"]), int(row["alternative"]), int(row["birth_cohort"]), row["sex"], int(row["age"])):
            (float(row["annual_death_probability"]), float(row["remaining_years_published"]))
            for row in DictReader(stream)
        }


def hazards(age, *, birth, sex, vintage=2026, alternative=2):
    table = life_table()
    return [-log1p(-table[vintage,alternative,birth,sex,i][0]) for i in range(age,120)]


def recorded_remaining(age, *, birth, sex, vintage=2026, alternative=2):
    return life_table()[vintage,alternative,birth,sex,age][1]


def adjusted_hazard(hazard, reduction, floor):
    protected = min(hazard,floor)
    return protected+(hazard-protected)*(1-reduction)


def survival(rates, years=None, *, tail_q=.50, reduction=0, floor=0, duration=None):
    horizon = len(rates) if years is None else years
    total = 0
    tail = -log1p(-tail_q)
    for i in range(horizon):
        risk = rates[i] if i<len(rates) else tail
        total += adjusted_hazard(risk,reduction,floor) if duration is None or i<duration else risk
    return exp(-total)


def median_remaining(rates, *, tail_q=.50, reduction=0, floor=0):
    cutoff = log(2)
    accumulated = 0
    for gap,risk in enumerate(rates):
        hazard = adjusted_hazard(risk,reduction,floor)
        if accumulated+hazard>=cutoff:
            return gap+(cutoff-accumulated)/hazard
        accumulated+=hazard
    tail = adjusted_hazard(-log1p(-tail_q),reduction,floor)
    return len(rates)+(cutoff-accumulated)/tail if tail else inf


def integrate_life(rates, *, tail_q=.50, reduction=0, floor=0, duration=None):
    waiting = 1.0
    mean = 0.0
    tail = -log1p(-tail_q)
    total = max(len(rates),duration or 0)
    for i in range(total):
        risk = rates[i] if i<len(rates) else tail
        hazard = adjusted_hazard(risk,reduction,floor) if duration is None or i<duration else risk
        mean += waiting * (-expm1(-hazard)/hazard if hazard else 1)
        waiting *= exp(-hazard)
    post_tail = adjusted_hazard(tail,reduction,floor) if duration is None else tail
    return mean+waiting/post_tail if post_tail else inf
