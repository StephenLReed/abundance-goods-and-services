"""Audit paid independent cavity inspection and retained corrective work."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite

YEAR_START=date(2036,1,1)
YEAR_END=date(2036,12,31)
CUTOFF=date(2038,9,30)


@dataclass(frozen=True)
class Machine:
    usable_transit_mm: float
    measured_with_deployed_payload_and_rigid_gear: bool
    independent_powered_translation_verified: bool
    whole_cavity_trip_and_recovery_untethered: bool

    def matches(self, strict=False):
        return (self.measured_with_deployed_payload_and_rigid_gear and self.independent_powered_translation_verified
                and isfinite(self.usable_transit_mm) and 0<self.usable_transit_mm<=(20 if strict else 50)
                and (not strict or self.whole_cavity_trip_and_recovery_untethered))


@dataclass(frozen=True)
class Inspection:
    original_job: str
    scheduled: date
    scheduled_before: date
    documentary_review: date
    accepted_in_original_window: bool
    verified_actionable_diagnostic_for_prespecified_condition: bool
    whole_device_recovered_and_parts_accounted: bool
    independent_cavity_path_access_and_machine_geometry_verified: bool
    basic_motion: Machine
    beyond_normal_launch_or_receipt_involved_human_guidance: bool
    completed_without_retry_or_remobilizing: bool
    authorized_verified_actual_work_started: bool

    def passes(self,kind):
        admitted = (self.scheduled_before<self.scheduled<=self.documentary_review<=CUTOFF
                    and self.accepted_in_original_window and self.verified_actionable_diagnostic_for_prespecified_condition
                    and self.whole_device_recovered_and_parts_accounted
                    and self.independent_cavity_path_access_and_machine_geometry_verified
                    and self.completed_without_retry_or_remobilizing and self.authorized_verified_actual_work_started)
        if kind=="matched":
            return admitted
        return (admitted and self.basic_motion.matches(strict=kind=="strict")
                and (kind!="autonomous" or not self.beyond_normal_launch_or_receipt_involved_human_guidance))


@dataclass(frozen=True)
class Programme:
    identifier: str
    independent_operator: str
    environment: str
    paid_us_qualified_actual_service: bool
    first_day: date
    first_original_jobs: tuple[Inspection,...]
    original_workload_frozen_and_preserved: bool
    route: str="mote"

    def passes(self,kind):
        if kind=="matched" and self.route not in {"borescope_or_large_crawler","accessible_or_human"}:
            return False
        if kind!="matched" and self.route!="mote":
            return False
        end=self.first_day+timedelta(days=89)
        if not (
            self.identifier and self.independent_operator and self.environment in {"property","machinery"}
            and self.paid_us_qualified_actual_service and self.original_workload_frozen_and_preserved
            and YEAR_START<=self.first_day<=end<=YEAR_END and len(self.first_original_jobs)>=30
            and len({r.original_job for r in self.first_original_jobs})==len(self.first_original_jobs)
            and all(r.original_job and self.first_day<=r.scheduled<=end for r in self.first_original_jobs)
        ):
            return False
        blocks={(r.scheduled-self.first_day).days//30 for r in self.first_original_jobs
                if r.authorized_verified_actual_work_started}
        return blocks=={0,1,2} and 20*sum(r.passes(kind) for r in self.first_original_jobs)>=17*len(self.first_original_jobs)


@dataclass(frozen=True)
class Repair:
    original_job: str
    scheduled: date
    scheduled_before: date
    audited_dry_safe_isolated_nonstructural: bool
    physically_completed_by_credited_tool: bool
    authorized_return_to_ordinary_duty: date | None
    continued_function_verified_on: date | None
    correction_and_functional_test_independently_accepted: bool
    declared_retained_metric_and_tolerance_verified: bool
    recovered_and_all_parts_counted_without_rescue_or_extra_repair: bool
    move: Machine
    independently_verified_concealed_wall_fixture_and_loss_cessation: bool=False
    predeclared_30_day_followup_grace_days: int=0

    def passes(self,strict=False,wall=False,matched=False):
        if not (
            self.original_job and YEAR_START<=self.scheduled<=YEAR_END and self.scheduled_before<self.scheduled
            and self.audited_dry_safe_isolated_nonstructural and self.physically_completed_by_credited_tool
            and self.authorized_return_to_ordinary_duty is not None and self.continued_function_verified_on is not None
            and self.scheduled<=self.authorized_return_to_ordinary_duty
            and self.predeclared_30_day_followup_grace_days>=0
            and self.authorized_return_to_ordinary_duty+timedelta(days=30)<=self.continued_function_verified_on
            <=min(YEAR_END,self.authorized_return_to_ordinary_duty+timedelta(days=30+self.predeclared_30_day_followup_grace_days))
            and self.correction_and_functional_test_independently_accepted
            and self.declared_retained_metric_and_tolerance_verified
            and self.recovered_and_all_parts_counted_without_rescue_or_extra_repair
        ):
            return False
        return ((matched or self.move.matches(strict=strict))
                and (not wall or self.independently_verified_concealed_wall_fixture_and_loss_cessation))


@dataclass(frozen=True)
class RepairCohort:
    inspection_programme: str
    independent_operator: str
    branch: str
    evidence_date: date
    original_first_ten_preserved_and_independently_audited: bool
    repair_jobs: tuple[Repair,...]

    def passes(self,strict=False):
        return (self.inspection_programme and self.independent_operator
                and self.branch in {"correction","wall_fixture","matched_repair"}
                and self.evidence_date<=CUTOFF and self.original_first_ten_preserved_and_independently_audited
                and len(self.repair_jobs)==10 and len({r.original_job for r in self.repair_jobs})==10
                and sum(r.passes(strict,self.branch=="wall_fixture",self.branch=="matched_repair")
                        and r.continued_function_verified_on<=self.evidence_date for r in self.repair_jobs)>=9)


def valid_pairs(programmes,scope):
    qualified=defaultdict(list)
    for p in programmes:
        if p.passes(scope):
            qualified[p.environment].append(p)
    return [(a,b) for a in qualified["property"] for b in qualified["machinery"]
            if a.independent_operator!=b.independent_operator]


def resolve(programmes,repairs,*,search_complete=False):
    if len({p.identifier for p in programmes})!=len(programmes):
        raise ValueError("Use one original programme per paid service cohort.")
    core=valid_pairs(programmes,"core")
    strict=valid_pairs(programmes,"strict")
    autonomy=valid_pairs(programmes,"autonomous")
    compared=valid_pairs(programmes,"matched")

    def qualifies_repair(pairs,branches,strict_repairs=False):
        allowed={(p.identifier,p.independent_operator) for pair in pairs for p in pair}
        return any((r.inspection_programme,r.independent_operator) in allowed and r.branch in branches
                   and r.passes(strict_repairs) for r in repairs)
    primary=qualifies_repair(core,{"correction","wall_fixture"})
    wall=qualifies_repair(core,{"wall_fixture"})
    strict_fix=qualifies_repair(strict,{"correction","wall_fixture"},strict_repairs=True)
    equivalent_repair=qualifies_repair(core+compared,{"matched_repair"})
    bigger=valid_pairs([p for p in programmes if p.route=="borescope_or_large_crawler"],"matched")
    accessible=valid_pairs([p for p in programmes if p.route=="accessible_or_human"],"matched")
    return dict(core_two_domains=bool(core),both_autonomous_routing=bool(autonomy),
                strict_two_domain_inspection=bool(strict),retained_correction=primary,retained_wall_fixture=wall,
                strict_inspection_and_repair=strict_fix,
                ordered_inspection="mote" if core else "unresolved" if not search_complete else
                                   "borescope_or_large_crawler" if bigger else "accessible_or_human" if accessible
                                   else "not_observed",
                ordered_repair="mote" if primary else "unresolved" if not search_complete else
                               "matched_repair" if equivalent_repair else "not_observed")
