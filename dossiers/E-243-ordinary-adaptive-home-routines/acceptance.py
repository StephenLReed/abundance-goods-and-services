"""Score consented physical outcomes and independent household strata."""

from dataclasses import dataclass
from datetime import date
from itertools import combinations
from random import Random
from statistics import mean

CUTOFF = date(2036, 9, 30)


@dataclass(frozen=True)
class Episode:
    event_id: int
    physical_domains: frozenset[str]
    clock_met: bool = True
    accepted: bool = True
    reference_unseen: bool = True
    newly_commanded: bool = False
    frozen_rules_fail: bool = False

    def passes(self, track):
        authority = self.newly_commanded == (track == "invoked")
        return len(self.physical_domains) >= 2 and self.clock_met and self.accepted and self.reference_unseen and authority


@dataclass(frozen=True)
class Home:
    identifier: str
    provider: str
    retrofit: bool
    first_year_cost: int
    enrolled: date
    started: date
    finished: date
    original: tuple[Episode, ...]
    exceptions: tuple[Episode, ...]
    independently_occupied_existing: bool = True
    unrelated_public_paid_offer: bool = True
    no_major_work_or_staff: bool = True
    independent_stop_fallback_authorization: bool = True
    material_defect_open: bool = False

    def passes(self, track):
        if not (self.independently_occupied_existing and self.unrelated_public_paid_offer
                and self.no_major_work_or_staff and self.independent_stop_fallback_authorization
                and not self.material_defect_open and 0 <= self.first_year_cost <= 1500
                and 0 <= (self.started - self.enrolled).days <= 28
                and (self.finished - self.started).days >= 56 and self.finished <= CUTOFF):
            return False
        ordinary, exceptions = self.original[:20], self.exceptions[:5]
        if len({e.event_id for e in ordinary}) != 20 or len({e.event_id for e in exceptions}) != 5:
            return False
        return (sum(e.passes(track) for e in ordinary) >= 16
                and sum(e.passes(track) and (track != "learned" or e.frozen_rules_fail)
                        for e in exceptions) >= 4
                and (track != "learned" or all(e.frozen_rules_fail for e in exceptions)))


def qualifying_cohort(enrolled, track):
    if track not in {"ordinary", "learned", "invoked"}:
        raise ValueError("Unrecognized evidence scope")
    if len(enrolled) > 40 or len({h.identifier for h in enrolled}) != len(enrolled):
        return ()
    eligible = sorted((h for h in enrolled if h.passes(track)), key=lambda h: (not h.retrofit, h.identifier))
    for first, second in combinations(sorted({h.provider for h in eligible}), 2):
        sides = [[h for h in eligible if h.provider == p] for p in (first, second)]
        if any(len(side) < 10 for side in sides):
            continue
        initial = sides[0][:10] + sides[1][:10]
        extra = [h for h in eligible if h.provider in {first, second} and h not in initial]
        cohort = initial + extra[:10]
        if len(cohort) == 30 and sum(h.retrofit for h in cohort) >= 10:
            return tuple(cohort)
    return ()


def mood_measure(blocks):
    """Evaluate variable, blinded holdout contrasts by resampling whole households."""
    if len(blocks) < 30:
        return (False, 0, 0, 0, 0)
    contrasts = []
    for probes in blocks.values():
        if len(probes) < 12 or len({desired for desired, *_ in probes}) < 2:
            return (False, 0, 0, 0, 0)
        contrasts.append(tuple(mean(int(wanted == proposed) - int(wanted == probe[index])
                                    for probe in probes for wanted, proposed in (probe[:2],))
                               for index in (2, 3)))
    rng = Random(2432036)
    n = len(contrasts)
    bootstrap = [tuple(map(mean, zip(*rng.choices(contrasts, k=n)))) for _ in range(10000)]
    effects = tuple(map(mean, zip(*contrasts)))
    floors = tuple(sorted(pair[index] for pair in bootstrap)[249] for index in (0, 1))
    return (all(x >= .10 for x in effects) and all(x > 0 for x in floors), *effects, *floors)


def fixture(provider, index, succeeds, learned, invoked=False):
    domains = frozenset(("lighting", "audio"))
    original = tuple(Episode(i, domains, i < (17 if succeeds else 15), newly_commanded=invoked)
                     for i in range(20))
    exceptions = tuple(Episode(i + 20, domains, i < 4, newly_commanded=invoked, frozen_rules_fail=learned)
                       for i in range(5))
    return Home(f"{provider}-{index}", provider, index < 6, 830, date(2036, 6, 1),
                date(2036, 6, 29), date(2036, 8, 24), original, exceptions)
