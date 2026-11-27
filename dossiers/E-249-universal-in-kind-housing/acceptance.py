"""Permanent-use housing offers and weighted original resident evidence."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

DIVISIONS = {"NE", "MA", "ENC", "WNC", "SA", "ESC", "WSC", "MT", "PAC"}
TERRITORIES = {"PR", "GU", "VI", "AS", "MP"}
START = date(2035, 10, 1)
END = date(2036, 9, 30)


@dataclass(frozen=True)
class Offer:
    original_id: str
    request_date: date
    dwelling_id: str
    communicated_date: date | None
    handover_available: date | None
    committed_tenure_days: int
    inspected_accessible_local_compatible: bool
    no_unavoidable_rent_utility_deposit_or_fee: bool
    funded_continuity_and_real_occupancy_or_independent_refusal: bool

    def timely(self, days):
        return (bool(self.dwelling_id) and self.communicated_date is not None and self.handover_available is not None
                and self.request_date <= self.communicated_date <= self.handover_available <= self.request_date + timedelta(days=days)
                and self.committed_tenure_days >= 365 and self.inspected_accessible_local_compatible
                and self.no_unavoidable_rent_utility_deposit_or_fee
                and self.funded_continuity_and_real_occupancy_or_independent_refusal)


def timely_share(offers, days):
    originals = tuple(o for o in offers if START <= o.request_date <= END)
    if not originals or len({o.original_id for o in originals}) != len(originals):
        return None
    bookings = defaultdict(list)
    for row in originals:
        if row.timely(days):
            bookings[row.dwelling_id].append(row)
    passed = 0
    for assigned in bookings.values():
        timeline = sorted(assigned, key=lambda row: row.handover_available)
        if any(right.handover_available < left.handover_available + timedelta(days=left.committed_tenure_days)
               for left, right in zip(timeline, timeline[1:])):
            return None
        passed += len(timeline)
    return passed / len(originals)


@dataclass(frozen=True)
class Region:
    region: str
    weight: int
    annual_continuous_lower: float
    annual_continuous_upper: float
    verified_original_frame_with_local_nonclaimant_capacity: bool


def verdict(regions, funded_universal_continuous, *, national=.8, territory_floor=False):
    if not funded_universal_continuous:
        return "fails"
    expected = DIVISIONS | TERRITORIES
    if len(regions) != len(expected) or {r.region for r in regions} != expected:
        return "unresolved"
    if any(not (r.weight > 0 and 0 <= r.annual_continuous_lower <= r.annual_continuous_upper <= 1
                and r.verified_original_frame_with_local_nonclaimant_capacity) for r in regions):
        return "unresolved"
    weight = sum(r.weight for r in regions)
    lower = sum(r.weight * r.annual_continuous_lower for r in regions) / weight
    upper = sum(r.weight * r.annual_continuous_upper for r in regions) / weight
    required = [r for r in regions if r.region in DIVISIONS or territory_floor]
    if upper < national or any(r.annual_continuous_upper < .5 for r in required):
        return "fails"
    if lower >= national and all(r.annual_continuous_lower >= .5 for r in required):
        return "qualifies"
    return "unresolved"
