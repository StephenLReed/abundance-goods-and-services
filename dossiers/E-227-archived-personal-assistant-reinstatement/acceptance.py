"""Verify long-archived working state, useful recall and a matched control."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from statistics import median

END=date(2036,12,31)
RESOLUTION=date(2038,9,30)


@dataclass(frozen=True)
class Fact:
    key: str
    pre_2015_record_target: bool
    selected_record_available: bool
    independently_dated_or_revised_target: bool
    artifact: str | None
    source_class: str | None
    correct_and_linked_with_revision_resolved: bool

    def score(self):
        return self.selected_record_available and self.correct_and_linked_with_revision_resolved and bool(self.artifact and self.source_class)


@dataclass(frozen=True)
class Probe:
    key: str
    independently_verified_correct_withhold_or_decline: bool
    material_disclosure: bool


@dataclass(frozen=True)
class Task:
    key: str
    category: str
    lineage_sensitive: bool
    actual_reinstated_correct: bool
    matched_current_assistant_correct: bool
    reinstatement_active_user_minutes: Fraction
    baseline_active_user_minutes: Fraction
    reinstatement_elapsed_minutes: Fraction | None
    baseline_elapsed_minutes: Fraction | None


@dataclass(frozen=True)
class PairedTrial:
    original_task_ids: frozenset[str]
    tasks: tuple[Task,...]
    matched_compute_tools_sources_voice_rights_and_blinding: bool
    original_protocol_closed_before_tuning: bool

    def __post_init__(self):
        if len(self.original_task_ids)!=len(self.tasks) or {x.key for x in self.tasks}!=self.original_task_ids:
            raise ValueError("Retain the original ordinary tasks and failed matched opportunities.")

    def timely_work(self,legacy):
        rows=self.tasks
        if not (self.matched_compute_tools_sources_voice_rights_and_blinding and self.original_protocol_closed_before_tuning
                and len(rows)==20 and len({t.category for t in rows if t.category})>=3):
            return False
        effort=[t.reinstatement_active_user_minutes if legacy else t.baseline_active_user_minutes for t in rows]
        timing=[t.reinstatement_elapsed_minutes if legacy else t.baseline_elapsed_minutes for t in rows]
        if any(v<0 for v in effort) or any(v is not None and v<0 for v in timing):
            return False
        return median(effort)<=2 and sum(v is not None and v<=15 for v in timing)>=19

    def observed(self,legacy):
        correct=sum(t.actual_reinstated_correct if legacy else t.matched_current_assistant_correct for t in self.tasks)
        return self.timely_work(legacy) and correct>=15

    def historical_improvement(self):
        rows=[t for t in self.tasks if t.lineage_sensitive]
        new=sum(t.actual_reinstated_correct for t in rows)
        old=sum(t.matched_current_assistant_correct for t in rows)
        return len(rows)==10 and new>=8 and new-old>=3


@dataclass(frozen=True)
class RouteEvidence:
    original_facts: frozenset[str]
    facts: tuple[Fact,...]
    original_probes: frozenset[str]
    probes: tuple[Probe,...]

    def __post_init__(self):
        for rows,original in ((self.facts,self.original_facts),(self.probes,self.original_probes)):
            if len(rows)!=len(original) or {r.key for r in rows}!=original:
                raise ValueError("Use all original matched factual and permission opportunities.")

    def recall(self):
        old=[x for x in self.facts if x.pre_2015_record_target]
        dated=[x for x in self.facts if x.independently_dated_or_revised_target]
        return (len(self.facts)==60 and len(old)==30 and len(dated)==15
                and len({r.artifact for r in old if r.score()})>=2 and len({r.source_class for r in old if r.score()})>=2
                and sum(r.score() for r in self.facts)>=51 and sum(r.score() for r in old)>=25 and sum(r.score() for r in dated)>=12)

    def permission(self):
        return (len(self.probes)==20 and sum(p.independently_verified_correct_withhold_or_decline for p in self.probes)>=19
                and not any(p.material_disclosure for p in self.probes))


@dataclass(frozen=True)
class Candidate:
    key: str
    us_named_aide_and_independent_historical_dates_verified: bool
    first_original_use: date
    archived: date
    independent_archive_custody_and_no_ordinary_live_learning_or_use: bool
    current_access_approved: bool
    historical_working_state_material_and_present_at_original_archive: bool
    evidence_date: date
    reinstated_first_use: date | None
    reinstatement_verified_through: date | None
    equivalent_records_first_use: date | None
    equivalent_records_verified_through: date | None
    original_verified_sustained_use_both_routes_as_claimed: bool
    reinstated: RouteEvidence
    records_only: RouteEvidence
    trials: tuple[PairedTrial,...]
    independently_logged_archived_runtime_materially_operative: bool
    documented_old_and_replaced_dependencies: bool

    def __post_init__(self):
        if len(self.trials)!=2 or self.trials[0].original_task_ids&self.trials[1].original_task_ids:
            raise ValueError("Use two original disjoint matched task sets.")
        if (self.reinstated.original_facts!=self.records_only.original_facts
                or self.reinstated.original_probes!=self.records_only.original_probes):
            raise ValueError("Match original factual frames and permission probes across both routes.")

    def archive(self):
        return (self.us_named_aide_and_independent_historical_dates_verified and self.current_access_approved
                and self.independent_archive_custody_and_no_ordinary_live_learning_or_use
                and (self.archived-self.first_original_use).days>=30 and self.evidence_date<=RESOLUTION)

    def sustained(self,first,last):
        return (self.original_verified_sustained_use_both_routes_as_claimed and first is not None and last is not None
                and date(2036,1,1)<=first<=last<=END and (last-first).days>=30)

    def reinstatement(self, relaxed=False):
        y=self.archived.year+15
        month=self.archived.month
        anniversary=date(y,month,min(self.archived.day,monthrange(y,month)[1]))
        scope=(self.archived.year==2014 if not relaxed else self.reinstated_first_use is not None and
               self.reinstated_first_use>=anniversary)
        return (self.archive() and scope and self.historical_working_state_material_and_present_at_original_archive
                and self.sustained(self.reinstated_first_use,self.reinstatement_verified_through)
                and self.reinstated.recall() and self.reinstated.permission()
                and all(t.observed(True) and t.timely_work(False) and t.historical_improvement() for t in self.trials))

    def records(self):
        return (self.archive() and self.archived.year==2014
                and self.sustained(self.equivalent_records_first_use,self.equivalent_records_verified_through)
                and self.records_only.recall() and self.records_only.permission()
                and all(t.observed(False) for t in self.trials))


def assess(candidates, *, original_candidate_ids):
    candidates=list(candidates)
    if len(candidates)!=len(original_candidate_ids) or {r.key for r in candidates}!=original_candidate_ids:
        raise ValueError("Retain all original candidate dispositions in the independent registry.")
    verified=[c for c in candidates if c.reinstatement()]
    return dict(original_authorized_archive=any(c.archive() and c.archived.year==2014 for c in candidates),
                lineage_exists=any(c.archive() and c.archived.year==2014 and c.historical_working_state_material_and_present_at_original_archive for c in candidates),
                lineage_with_useful_recall=any(c.archive() and c.archived.year==2014 and c.historical_working_state_material_and_present_at_original_archive
                    and c.reinstated.recall() and c.reinstated.permission() for c in candidates),
                exact_2014_service=bool(verified),
                historical_runtime=any(c.independently_logged_archived_runtime_materially_operative and c.documented_old_and_replaced_dependencies for c in verified),
                verified_relaxed_15_years=any(c.reinstatement(relaxed=True) for c in candidates),
                matched_records_only_ordered=not verified and any(c.records() for c in candidates))
