"""Score actionable scouting only on the exact same original carry-and-camp trips."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction


@dataclass(frozen=True)
class OriginalTrip:
    original_id: str
    operator: str
    site: str
    quarter: int
    original_route_class: str
    accepted_parent_carry_and_camp: bool


@dataclass(frozen=True)
class ScoutReport:
    original_id: str
    covered_original_route_metres_ahead: Fraction
    independently_matched_distance_metres: Fraction
    actual_aerial_observation_on: datetime
    presented_on: datetime
    first_entry_on: datetime
    last_practical_decision_on: datetime
    operation_authorized_and_remote_supervised: bool
    automatically_flown_and_information_presented: bool
    approved_party_terrain_and_useful_condition_or_passable_detour: bool
    independently_verified_real_flight: bool
    rescue_or_drill_stream: bool = False

    def valid(self):
        return (self.covered_original_route_metres_ahead >= 300
                and 0 <= self.independently_matched_distance_metres <= 25
                and self.actual_aerial_observation_on <= self.presented_on < self.first_entry_on
                and self.last_practical_decision_on-self.presented_on >= timedelta(minutes=5)
                and self.operation_authorized_and_remote_supervised
                and self.automatically_flown_and_information_presented
                and self.approved_party_terrain_and_useful_condition_or_passable_detour
                and self.independently_verified_real_flight and not self.rescue_or_drill_stream)


@dataclass(frozen=True)
class HeldOutRoute:
    operator: str
    quarter: int
    original_route_id: str
    obstructed: bool
    independently_inspected_ground_truth_and_verified_report: bool


def route_audited(rows, op_quarters):
    keys = {(r.operator,r.quarter,r.original_route_id) for r in rows}
    if len(keys)!=len(rows):
        raise ValueError("Reconcile the original held-out route observations once per operator and period.")
    for op,q in op_quarters:
        inspections = [r for r in rows if (r.operator,r.quarter)==(op,q)]
        if (len(inspections)<25 or {r.obstructed for r in inspections}!={False,True}
                or any(not r.original_route_id or not r.independently_inspected_ground_truth_and_verified_report for r in inspections)):
            return False
    return True


def evaluate(parent_trips, scouting_reports, route_reviews, *, original_frozen_counts, expected_parent_operator_sites,
             independently_verified_e193_same_trip_exact, independently_matched_parent_original_ids,
             supervised_and_authorized_site_operations, matched_guided_alternative_independently_qualified=False):
    parents = list(parent_trips)
    reports = list(scouting_reports)
    ids = {r.original_id for r in parents}
    by_id = {r.original_id:r for r in reports}
    if (len(ids)!=len(parents) or len(by_id)!=len(reports) or not by_id.keys()<=ids
            or any(not p.original_id or p.quarter not in (2,3) for p in parents)):
        raise ValueError("Keep original parent trips, joined reports and duplicates separate.")
    observed = Counter((p.operator,p.site,p.quarter,p.original_route_class) for p in parents)
    if observed!=original_frozen_counts:
        raise ValueError("The original operator/site/period/route-class counts must reconcile to E-193.")
    strata = [
        lambda r: (r.operator,r.quarter),
        lambda r: (r.operator,r.site,r.quarter),
        lambda r: (r.operator,r.original_route_class,r.quarter),
    ]
    good = []
    for trip in parents:
        report = by_id.get(trip.original_id)
        if (trip.accepted_parent_carry_and_camp and report and report.valid()
                and report.presented_on.year == 2036 and (report.presented_on.month - 1)//3 + 1 == trip.quarter):
            good.append(trip)
    detail = {}
    for group, group_name, minimum in zip(strata,("operator_quarter","site_quarter","class_quarter"),(100,25,25)):
        totals = Counter(map(group,parents))
        seen = Counter(map(group,good))
        detail[group_name] = {k:(m,seen[k],m>=minimum and Fraction(seen[k],m)>=Fraction(9,10)) for k,m in totals.items()}
    op_quarters = set(detail["operator_quarter"])
    operators = {p.operator for p in parents}
    sites = {(p.operator,p.site) for p in parents}
    same_sites_both_quarters = {(p.operator,p.site,p.quarter) for p in parents} == {
        (o,s,q) for o,s in expected_parent_operator_sites for q in (2,3)
    }
    original_ready = (independently_verified_e193_same_trip_exact and independently_matched_parent_original_ids
                      and same_sites_both_quarters and len(operators)>=2 and sites==expected_parent_operator_sites
                      and len({s for _,s in sites})==len(sites)
                      and all(sum(o==op for o,_ in sites)>=2 for op in operators))
    held_out = route_audited(list(route_reviews),op_quarters)
    exact = (original_ready and held_out and supervised_and_authorized_site_operations
             and all(a[2] for d in detail.values() for a in d.values()))
    return dict(exact=exact,parent_scope=original_ready,held_out_route_review=held_out,
                joined_count=len(good),original_count=len(parents),claims_by_stratum=detail,
                ordered_guided_alternative=not exact and independently_matched_parent_original_ids
                    and matched_guided_alternative_independently_qualified)
