"""Audit repeated beach and trail operations on their frozen period and site denominators."""

from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

FAMILIES = {"shade", "rail_application", "water", "carry", "camp"}
CUSTOMER_FAMILIES = FAMILIES - {"water"}
FLOOR = Fraction(9, 10)


@dataclass(frozen=True)
class SitePeriod:
    family: str
    operator: str
    site: str
    quarter: int
    original_opportunities: int
    accepted: int
    externally_sampled_original: int
    distinct_parties: frozenset[str]
    permitted_paid_and_audited: bool
    first_day: date
    last_day: date
    commercial_active_weeks: int
    function_evidence_and_safety_verified: bool
    same_original_joint_use_and_common_service: bool = False

    def passes(self):
        if not 0 <= self.accepted <= self.original_opportunities or not 0 <= self.externally_sampled_original <= self.original_opportunities:
            raise ValueError("Invalid counts in original site-period ledger.")
        begin, end = (date(2036, 4, 1), date(2036, 6, 30)) if self.quarter == 2 else (date(2036, 7, 1), date(2036, 9, 30))
        return (begin <= self.first_day <= self.last_day <= end and self.last_day-self.first_day >= timedelta(days=27)
                and self.commercial_active_weeks >= 4 and self.original_opportunities >= 25
                and self.externally_sampled_original >= 25 and len(self.distinct_parties) <= self.original_opportunities
                and Fraction(self.accepted,self.original_opportunities) >= FLOOR
                and self.permitted_paid_and_audited and self.function_evidence_and_safety_verified)


@dataclass(frozen=True)
class WaterReview:
    operator: str
    quarter: int
    scheduled_patrol_hours: Fraction
    fulfilled_hours: Fraction
    audited_category_counts: tuple[tuple[int, int], ...]
    nonincident_distinct_original: int
    false_notifications: int
    site_weather_cluster_aware_one_sided_upper95: Fraction | None
    actual_and_drill_separated_and_named_handoff_verified: bool
    machine_origin_independent: bool = False

    def passes(self):
        if not 0 <= self.fulfilled_hours <= self.scheduled_patrol_hours or not 0 <= self.false_notifications <= self.nonincident_distinct_original:
            raise ValueError("Invalid independently reviewed patrol counts.")
        if any(not 0 <= hit <= total for total,hit in self.audited_category_counts):
            raise ValueError("Invalid category recall counts.")
        bound = self.site_weather_cluster_aware_one_sided_upper95
        return (self.scheduled_patrol_hours >= 100 and self.fulfilled_hours/self.scheduled_patrol_hours >= FLOOR
                and len(self.audited_category_counts) >= 2
                and sum(total for total,_ in self.audited_category_counts) >= 50
                and all(total >= 25 and Fraction(hit,total) >= FLOOR for total,hit in self.audited_category_counts)
                and self.nonincident_distinct_original >= 300 and bound is not None
                and Fraction(self.false_notifications,self.nonincident_distinct_original) <= bound <= Fraction(1,100)
                and self.actual_and_drill_separated_and_named_handoff_verified)


@dataclass(frozen=True)
class RouteClass:
    operator: str
    quarter: int
    route_class: str
    original_trips: int
    both_qualified: int

    def passes(self):
        if not 0 <= self.both_qualified <= self.original_trips:
            raise ValueError("Invalid paired route class counts.")
        return self.original_trips >= 25 and Fraction(self.both_qualified,self.original_trips) >= FLOOR


def frame_passes(rows, frozen_sites, *, operation_min, customer_scope, fixed_identities):
    sites = set(frozen_sites)
    keys = {(r.operator,r.site,r.quarter) for r in rows}
    ops = {op for op,_ in sites}
    if (len(keys) != len(rows) or len({site for _,site in sites}) != len(sites)
            or any(k[2] not in {2,3} for k in keys) or keys - {(op,s,q) for op,s in sites for q in (2,3)}):
        raise ValueError("Reconcile unique original permitted sites, operators and periods.")
    if (not fixed_identities or len(ops)<2 or keys!={(o,s,q) for o,s in sites for q in (2,3)}
            or any(sum(o==op for o,_ in sites)<2 for op in ops) or not all(row.passes() for row in rows)):
        return False
    for quarter in (2,3):
        by_q = [r for r in rows if r.quarter==quarter]
        if customer_scope and len(set().union(*(r.distinct_parties for r in by_q)))<100:
            return False
        for operator in ops:
            subset = [r for r in by_q if r.operator==operator]
            count = sum(r.original_opportunities for r in subset)
            if count<operation_min or sum(r.accepted for r in subset)<FLOOR*count:
                return False
    return True


def route_passes(routes, declared_route_classes, trail_cells):
    keys = {(r.operator,r.quarter,r.route_class) for r in routes}
    if len(keys)!=len(routes):
        raise ValueError("Reconcile each original trail class once.")
    if not keys or keys!=set(declared_route_classes) or not all(r.passes() for r in routes):
        return False
    for key in {(r.operator,r.quarter) for r in trail_cells} | {k[:2] for k in keys}:
        site = [r for r in trail_cells if (r.operator,r.quarter)==key]
        tracks = [r for r in routes if (r.operator,r.quarter)==key]
        if (not tracks or not site or sum(r.original_trips for r in tracks)!=sum(r.original_opportunities for r in site)
                or sum(r.both_qualified for r in tracks)!=sum(r.accepted for r in site)):
            return False
    return True


def evaluate(cells, declared_site_frames, water_reviews, route_classes, declared_route_classes, *,
             independent_original_identity_and_scope_audited, shade_amenities_verified,
             staffed_comparator_independently_qualified=False):
    rows = list(cells)
    water_list = list(water_reviews)
    water_key = {(r.operator,r.quarter):r for r in water_list}
    if len(water_list)!=len(water_key):
        raise ValueError("Reconcile each original water operator-period once.")
    coverage = {}
    for family in FAMILIES | {"beach_package","trail_package"}:
        used = [r for r in rows if r.family==family]
        sites = declared_site_frames.get(family,set())
        coverage[family] = frame_passes(used,sites,operation_min=(50 if family=="beach_package" else 100),
                                        customer_scope=family in CUSTOMER_FAMILIES,
                                        fixed_identities=independent_original_identity_and_scope_audited)
    expected_water = {(op,q) for op,_ in declared_site_frames.get("water",set()) for q in (2,3)}
    coverage["water"] = coverage["water"] and expected_water <= water_key.keys() and all(water_key[k].passes() for k in expected_water)
    beach = (coverage["beach_package"] and shade_amenities_verified
             and all(coverage[f] for f in ("shade","rail_application","water"))
             and all(declared_site_frames["beach_package"]<=declared_site_frames[f] for f in ("shade","rail_application","water"))
             and all(r.same_original_joint_use_and_common_service and len(r.distinct_parties)>=25
                     for r in rows if r.family=="beach_package")
             and all(len(set().union(*(r.distinct_parties for r in rows if r.family=="beach_package"
                                       and (r.operator,r.quarter)==(op,q))))>=50
                     for op,_ in declared_site_frames["beach_package"] for q in (2,3)))
    trail_rows = [r for r in rows if r.family=="trail_package"]
    trail = (coverage["trail_package"] and coverage["carry"] and coverage["camp"]
             and all(declared_site_frames["trail_package"]<=declared_site_frames[f] for f in ("carry","camp"))
             and all(r.same_original_joint_use_and_common_service for r in trail_rows)
             and route_passes(list(route_classes),declared_route_classes,trail_rows))
    both = beach and trail
    expanded = both and all(len(declared_site_frames[p])>=20 and len({o for o,_ in declared_site_frames[p]})>=4
                            for p in ("beach_package","trail_package"))
    return dict(family_gates={f:coverage[f] for f in FAMILIES},all_five=all(coverage[f] for f in FAMILIES),
                full_beach=beach,same_trip_carry_and_camp=trail,exact_joint=both,expanded=expanded,
                verified_independent_water_detection=coverage["water"] and all(water_key[k].machine_origin_independent for k in expected_water),
                ordered_staffed=not both and independent_original_identity_and_scope_audited and staffed_comparator_independently_qualified)
