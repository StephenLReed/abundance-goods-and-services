"""Score original jobs and separately verified lifecycle challenges."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from fractions import Fraction
from itertools import combinations

CONTEXTS={"household","contributors"}
QUARTERS={2,4}


@dataclass(frozen=True)
class Job:
    key: str
    household: str
    collection: str
    record_day: date
    real_trip: bool
    capture_context: str
    ingest_checkpoint: datetime
    complete_authorized_receipt: datetime | None
    confirmed_playback_and_acceptance: datetime | None
    output_seconds: int
    capture_devices_or_contributors: int
    eligible_clip_count: int
    eligible_video_seconds: int
    documented_trip_events: int
    private_clean_relevant_playback_with_accepted_source_index: bool
    source_manifest_and_scope_independently_verified: bool
    material_unauthorized_release_or_protected_inclusion: bool
    approved_intelligible_source_story: bool
    available_must_include_events: int
    included_must_include_events: int
    irrelevant_output_seconds: int
    material_identity_chronology_or_provenance_error: bool
    substantive_owner_revision_seconds: int
    prior_taste_explicitly_released_and_applied: bool
    final_file_approved: str | None
    owner_private_file: str | None
    private_file_available: datetime | None
    original_return: datetime | None
    actual_return: datetime | None

    def montage(self):
        received=self.complete_authorized_receipt
        finished=self.confirmed_playback_and_acceptance
        if received is None or finished is None:
            return False
        return (received<=finished<=min(received,self.ingest_checkpoint)+timedelta(hours=24)
                and 120<=self.output_seconds<=300 and self.capture_devices_or_contributors>=2
                and self.eligible_clip_count>=12 and self.eligible_video_seconds>=900 and self.documented_trip_events>=3
                and self.private_clean_relevant_playback_with_accepted_source_index
                and self.source_manifest_and_scope_independently_verified
                and not self.material_unauthorized_release_or_protected_inclusion)

    def story(self):
        return (self.montage() and self.approved_intelligible_source_story
                and 0<self.available_must_include_events and 0<=self.included_must_include_events<=self.available_must_include_events
                and 5*self.included_must_include_events>=4*self.available_must_include_events
                and 0<=10*self.irrelevant_output_seconds<=self.output_seconds
                and not self.material_identity_chronology_or_provenance_error)

    def persona(self):
        return (self.story() and 0<=self.substantive_owner_revision_seconds<=300
                and self.prior_taste_explicitly_released_and_applied)

    def by_return(self):
        timestamps=(self.private_file_available,self.confirmed_playback_and_acceptance,
                    self.original_return,self.actual_return)
        return (self.real_trip and self.persona() and self.final_file_approved and self.final_file_approved==self.owner_private_file
                and all(t is not None for t in timestamps)
                and max(timestamps[:2])<=min(timestamps[2:]))


@dataclass(frozen=True)
class Lifecycle:
    key: str
    generation_reuse_stopped_immediately: bool
    deadline_compliant_replacement_when_requested_and_feasible: bool
    provider_and_controlled_shared_outputs_withdrawn_within_24h: bool
    inaccessible_routine_backup_lost_and_disclosed_within_30d: bool
    next_runs_and_restore_remained_clean: bool
    independent_log_of_authorized_external_and_offline_copies: bool
    unauthorized_access_after_deadline: bool

    def passes(self):
        return (self.generation_reuse_stopped_immediately and self.deadline_compliant_replacement_when_requested_and_feasible
                and self.provider_and_controlled_shared_outputs_withdrawn_within_24h
                and self.inaccessible_routine_backup_lost_and_disclosed_within_30d and self.next_runs_and_restore_remained_clean
                and self.independent_log_of_authorized_external_and_offline_copies and not self.unauthorized_access_after_deadline)


@dataclass(frozen=True)
class Cohort:
    provider: str
    quarter: int
    original_audit_ids: frozenset[str]
    original_repeat_sampling_ids: frozenset[str]
    audit: tuple[Job,...]
    original_repeat_frame: tuple[Job,...]
    adult_paid_us_households: frozenset[str]
    independent_protocol_and_population_verified: bool
    masked_narrative_gain_mean: Fraction
    clustered_narrative_gain_lower: Fraction
    matched_persona_original_pairs: int
    matched_persona_households: int
    matched_persona_preference_gain: Fraction
    clustered_preference_gain_lower: Fraction
    lifecycle_original_ids: frozenset[str]
    lifecycle_challenges: tuple[Lifecycle,...]

    def __post_init__(self):
        for rows,ids in ((self.audit,self.original_audit_ids),(self.original_repeat_frame,self.original_repeat_sampling_ids),
                         (self.lifecycle_challenges,self.lifecycle_original_ids)):
            if len(rows)!=len(ids) or {x.key for x in rows}!=ids:
                raise ValueError("Preserve separately frozen original identifiers, including failed events.")
        for j in (*self.audit,*self.original_repeat_frame):
            if j.capture_context not in CONTEXTS or not self.in_quarter(j.ingest_checkpoint):
                raise ValueError("Each original obligation belongs to one capture context and the frozen quarter.")
        audit_by_id={j.key:j for j in self.audit}
        if any(j.key in audit_by_id and audit_by_id[j.key]!=j for j in self.original_repeat_frame):
            raise ValueError("An original job's evidence must agree across ledgers.")

    def in_quarter(self, moment):
        return moment is not None and moment.year==2036 and (moment.month-1)//3+1==self.quarter

    def audit_pass(self, predicate, *, trips_only=False):
        trips=[j for j in self.audit if j.real_trip]
        subsets=[self.audit,trips,*([j for j in self.audit if j.capture_context==c] for c in CONTEXTS)]
        if (not self.independent_protocol_and_population_verified or len(self.audit)<200
                or len({j.household for j in self.audit})<80 or len(trips)<100 or any(len(s)<50 for s in subsets[2:])
                or any(j.material_unauthorized_release_or_protected_inclusion for j in self.audit)):
            return False
        return all(10*sum(bool(predicate(j)) for j in s)>=9*len(s) for s in ([trips] if trips_only else subsets))

    def repeat(self, predicate, *, return_extension=False):
        work={}
        for j in self.original_repeat_frame:
            if (j.household in self.adult_paid_us_households
                    and self.in_quarter(j.confirmed_playback_and_acceptance) and predicate(j)):
                work.setdefault(j.household,[]).append(j)
        def qualifying_pair(x,y):
            return (x.collection!=y.collection and abs((x.record_day-y.record_day).days)>=14
                    and (x.real_trip or y.real_trip)
                    and (not return_extension or any(j.by_return() for j in (x,y))))
        return {h for h,rows in work.items() if any(qualifying_pair(x,y) for x,y in combinations(rows,2))}

    def story_study(self):
        return self.masked_narrative_gain_mean>=Fraction(1,2) and self.clustered_narrative_gain_lower>0

    def preference_study(self):
        return (self.matched_persona_original_pairs>=100 and self.matched_persona_households>=50
                and self.matched_persona_preference_gain>=Fraction(1,10) and self.clustered_preference_gain_lower>0)


def score(cohorts, *, independently_verified_provider_ids, household_reach_lower_by_quarter=None):
    cohorts=list(cohorts)
    by={(c.provider,c.quarter):c for c in cohorts}
    expected={(p,q) for p in independently_verified_provider_ids for q in QUARTERS}
    if len(independently_verified_provider_ids)!=2 or set(by)!=expected or len(by)!=len(cohorts):
        raise ValueError("Submit the frozen two independent paid U.S. providers and separate Q2/Q4 cohorts.")

    def scale(predicate, *, by_return=False):
        repeat={k:c.repeat(predicate,return_extension=by_return) for k,c in by.items()}
        return (all(len(s)>=100 for s in repeat.values())
                and all(len(set.union(*(s for (_,q),s in repeat.items() if q==quarter)))>=1000 for quarter in QUARTERS))

    montage=all(c.audit_pass(Job.montage) for c in cohorts) and scale(Job.montage)
    story=montage and all(c.audit_pass(Job.story) and c.story_study() for c in cohorts) and scale(Job.story)
    persona=story and all(c.audit_pass(Job.persona) and c.preference_study() for c in cohorts) and scale(Job.persona)
    ready=(persona and all(c.audit_pass(Job.by_return,trips_only=True) for c in cohorts)
           and scale(Job.persona,by_return=True))
    lifecycle=persona and all(len(c.lifecycle_challenges)>=200 and all(x.passes() for x in c.lifecycle_challenges) for c in cohorts)
    reach=household_reach_lower_by_quarter
    return dict(paid_montage=montage,story=story,repeat_persona=persona,verified_lifecycle=lifecycle,ready_by_return=ready,
                both=lifecycle and ready,reach_1pct=bool(persona and reach and set(reach)==QUARTERS
                    and all(Fraction(1,100)<=v<=1 for v in reach.values())))
