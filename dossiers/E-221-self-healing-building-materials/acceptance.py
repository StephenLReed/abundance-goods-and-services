"""Verify field leakage, linked repetition, deployment and independently credited repair."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite

CUTOFF = date(2038, 9, 30)
SERVICE_END = date(2036, 12, 31)


def next_year(day):
    return day.replace(year=day.year+1, day=28) if (day.month, day.day)==(2, 29) else day.replace(year=day.year+1)


@dataclass(frozen=True)
class Cycle:
    crack_id: str
    member_id: str
    location_id: str
    discovery: date
    eligible_ordinary_service_and_initial_leak_verified: bool
    width_mm: float
    baseline_leakage: float
    first_pass_measurement: date | None
    measured_initial_leakage_after: float | None
    followup_measurement: date | None
    measured_durable_leakage_after: float | None
    measurement_boundaries_equivalent_and_independent: bool
    withdrawn_unsafe_or_unplanned_external_repair: bool=False

    def passes(self):
        if not (
            self.crack_id and self.member_id and self.location_id
            and self.eligible_ordinary_service_and_initial_leak_verified
            and .20<=self.width_mm<=.50 and isfinite(self.baseline_leakage) and self.baseline_leakage>0
            and self.measurement_boundaries_equivalent_and_independent
            and not self.withdrawn_unsafe_or_unplanned_external_repair
            and self.first_pass_measurement is not None and self.followup_measurement is not None
            and self.discovery<=self.first_pass_measurement<=self.discovery+timedelta(days=90)
            and next_year(self.first_pass_measurement)<=self.followup_measurement<=SERVICE_END
        ):
            return False
        return all(v is not None and isfinite(v) and 0<=v<=self.baseline_leakage/5
                   for v in (self.measured_initial_leakage_after, self.measured_durable_leakage_after))


@dataclass(frozen=True)
class Case:
    sequence_key: str
    project_id: str
    independent_project_controller: str
    unrelated_buyer: str
    original_class_cycle: Cycle
    second_cycle: Cycle | None=None
    independently_linked_fresh_ordinary_excursion: bool=False

    def repeats(self, same_location):
        a, b = self.original_class_cycle, self.second_cycle
        if not (b and self.independently_linked_fresh_ordinary_excursion and a.passes() and b.passes()
                and a.member_id==b.member_id and a.crack_id!=b.crack_id and a.first_pass_measurement<b.discovery):
            return False
        if same_location:
            return a.location_id==b.location_id and a.followup_measurement<=b.discovery
        return a.location_id!=b.location_id


@dataclass(frozen=True)
class Audit:
    class_id: str
    cases: tuple[Case, ...]
    evidence_date: date
    original_eligible_cases_frozen_and_accounted: bool
    matched_independent_unmodified_comparator_and_supported_difference: bool
    independent_cluster_analysis_prespecified_and_reconciled: bool
    conservative_clustered_lower_bound: float
    pathway: str
    verified_matches_inactive_biological_counterpart: bool=False

    def passes(self):
        if (len({r.sequence_key for r in self.cases})!=len(self.cases)
                or len({(r.project_id,r.original_class_cycle.member_id,r.original_class_cycle.crack_id)
                        for r in self.cases})!=len(self.cases)):
            raise ValueError("Retain one record for every originally enrolled case.")
        if not (
            bool(self.class_id) and self.pathway in {"nonliving","biological","external"}
            and self.evidence_date<=CUTOFF and len(self.cases)>=30
            and len({r.project_id for r in self.cases if r.project_id})>=3
            and len({r.independent_project_controller for r in self.cases if r.independent_project_controller})>=3
            and len({r.unrelated_buyer for r in self.cases if r.unrelated_buyer})>=2
            and self.original_eligible_cases_frozen_and_accounted
            and self.matched_independent_unmodified_comparator_and_supported_difference
            and self.independent_cluster_analysis_prespecified_and_reconciled
        ):
            return False
        successes = sum(r.original_class_cycle.passes() and r.original_class_cycle.followup_measurement<=self.evidence_date
                        for r in self.cases)
        return .90<=self.conservative_clustered_lower_bound<=successes/len(self.cases)


@dataclass(frozen=True)
class RepeatAudit:
    class_id: str
    cases: tuple[Case, ...]
    same_location: bool
    independent_followup_admission_and_comparator_verified: bool
    clustered_lower_bound: float
    evidence_date: date

    def passes(self):
        if not (
            self.independent_followup_admission_and_comparator_verified and self.evidence_date<=CUTOFF
            and len(self.cases)>=30 and len({r.sequence_key for r in self.cases})==len(self.cases)
            and len({r.project_id for r in self.cases if r.project_id})>=3
            and len({r.independent_project_controller for r in self.cases if r.independent_project_controller})>=3
            and len({r.unrelated_buyer for r in self.cases if r.unrelated_buyer})>=2
        ):
            return False
        all_cracks = [(r.project_id,c.member_id,c.crack_id) for r in self.cases
                      for c in (r.original_class_cycle,r.second_cycle) if c is not None]
        if len(set(all_cracks))!=len(all_cracks):
            return False
        passed = sum(r.repeats(self.same_location) and r.second_cycle.followup_measurement<=self.evidence_date
                     for r in self.cases)
        return .90<=self.clustered_lower_bound<=passed/len(self.cases)


@dataclass(frozen=True)
class Deployment:
    project_id: str
    class_id: str
    us_market: str
    independent_buyer: str
    verified_us_acceptance_installation_and_paid_2035_and_2036: bool
    evidence_date: date


@dataclass(frozen=True)
class Property:
    pristine: float
    damaged: float
    healed: float
    loss_uncertainty: float

    def meets(self):
        if not (all(isfinite(x) and x>=0 for x in (self.pristine,self.damaged,self.healed,self.loss_uncertainty))
                and self.pristine>0):
            return False
        delta=self.pristine-self.damaged
        return delta>self.loss_uncertainty and delta>=self.pristine*.10 and self.healed-self.damaged>=delta*.8


@dataclass(frozen=True)
class Structural:
    class_id: str
    independent_programme_id: str
    representative_member_tests_and_field_comparator_verified: bool
    independent_engineering_acceptance_for_credited_loads: bool
    relevant_fatigue_fire_bond_deformation_and_durability_verified: bool
    independent_approval_start: date
    verified_year_in_service: date
    evidence_date: date
    load: Property
    stiffness: Property
    depth_mm: float=0
    projected_area_cm2: float=0
    observed_bonded_load_transmitting_volume_fraction: float=0
    verified_bond_provenance_and_no_inserted_material_at_defect: bool=False

    def qualifies(self):
        return (self.class_id and self.independent_programme_id
                and self.representative_member_tests_and_field_comparator_verified
                and self.independent_engineering_acceptance_for_credited_loads
                and self.relevant_fatigue_fire_bond_deformation_and_durability_verified
                and next_year(self.independent_approval_start)<=self.verified_year_in_service<=SERVICE_END
                and self.verified_year_in_service<=self.evidence_date<=CUTOFF
                and self.load.meets() and self.stiffness.meets())

    def has_regrowth(self):
        return (self.qualifies() and isfinite(self.depth_mm) and isfinite(self.projected_area_cm2)
                and self.depth_mm>=10 and self.projected_area_cm2>=25
                and .90<=self.observed_bonded_load_transmitting_volume_fraction<=1
                and self.verified_bond_provenance_and_no_inserted_material_at_defect)


def resolve(audits, repeats=(), installs=(), structural=(), *, national_search_complete=False):
    all_ids={(a.class_id,a.pathway) for a in audits}
    if len(all_ids)!=len(audits):
        raise ValueError("One reconciled audit per class and pathway.")
    categories=defaultdict(set)
    for a in audits:
        if a.passes():
            if a.pathway=="biological" and not a.verified_matches_inactive_biological_counterpart:
                categories["mechanism_unresolved"].add(a.class_id)
            else:
                categories[a.pathway].add(a.class_id)
    autonomous=categories["biological"]|categories["nonliving"]|categories["mechanism_unresolved"]
    covered=defaultdict(list)
    for d in installs:
        if (d.class_id in autonomous and d.project_id and d.us_market and d.independent_buyer
                and d.verified_us_acceptance_installation_and_paid_2035_and_2036 and d.evidence_date<=CUTOFF):
            covered[d.class_id].append(d)
    durable={k for k,b in covered.items() if len({d.project_id for d in b})>=50
             and len({d.us_market for d in b})>=3 and len({d.independent_buyer for d in b})>=10
             and len(b)==len({d.project_id for d in b})}
    safe=defaultdict(set)
    regrown=defaultdict(set)
    for s in structural:
        if s.class_id in autonomous and s.qualifies():
            safe[s.class_id].add(s.independent_programme_id)
            if s.class_id in categories["biological"] and s.has_regrowth():
                regrown[s.class_id].add(s.independent_programme_id)
    return dict(autonomous=sorted(autonomous), biological=sorted(categories["biological"]),
                nonliving=sorted(categories["nonliving"]), durable_market=sorted(durable),
                repeat_same_location=sorted({r.class_id for r in repeats if r.class_id in autonomous
                                             and r.same_location and r.passes()}),
                repeat_new_crack=sorted({r.class_id for r in repeats if r.class_id in autonomous
                                         and not r.same_location and r.passes()}),
                approved_structural_recovery=sorted(k for k,v in safe.items() if len(v)>=2),
                structural_regrowth=sorted(k for k,v in regrown.items() if len(v)>=2),
                ordered_external="superseded" if autonomous else "unresolved" if not national_search_complete else
                                 "verified" if categories["external"] else "not_observed")
