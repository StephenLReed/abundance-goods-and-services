"""Score independent alarm deployment and registered original crossover mornings."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean

ARMS=("causal","matched","fixed")
QUARTERS=(2,4)


@dataclass(frozen=True)
class DeployedHome:
    home: str
    quarter: int
    original_audited_cue_days: tuple[datetime,...]
    active_paid_us_and_current_sensor_policy_verified: bool
    adhered_sensor_and_room_actuation_verified: bool=False

    def passed(self):
        days={d.date() for d in self.original_audited_cue_days}
        return (self.active_paid_us_and_current_sensor_policy_verified and self.quarter in QUARTERS and len(days)>=10
                and {(d.year,(d.month-1)//3+1) for d in days}=={(2036,self.quarter)}
                and (max(days)-min(days)).days>=21)


@dataclass(frozen=True)
class Morning:
    participant: str
    arm: str
    assigned_key: str
    deadline: datetime
    earliest_cue: datetime
    first_intervention: datetime | None
    reference_precue_stage: str | None
    sustained_awake_onset: datetime | None
    independently_documented_ten_minutes_awake_and_ack: bool
    total_uninterrupted_and_fragmented_sleep_minutes: float | None

    def waking(self):
        return self.sustained_awake_onset if self.independently_documented_ten_minutes_awake_and_ack else None

    def target(self):
        waking=self.waking()
        cue=self.first_intervention
        return (cue is not None and self.earliest_cue<=cue<=self.deadline and self.reference_precue_stage in ('N1','N2')
                and waking is not None and cue<=waking<=cue+timedelta(minutes=5))

    def late(self):
        waking=self.waking()
        return waking is None or waking>self.deadline+timedelta(minutes=5)


@dataclass(frozen=True)
class Trial:
    original_assignments: frozenset[tuple[str,str,str]]
    mornings: tuple[Morning,...]
    assigned_blind_matched_policy_and_reference_verified: bool
    missing_data_plan_and_within_person_analysis_verified: bool
    effect_lower95: float
    objective_vigilance_standard_improvement: float
    objective_vigilance_lower95: float
    objective_prespecified_five_minute_test_verified: bool
    completed_mean_sleep_minutes_all_assigned: dict[str,float]

    def passed(self):
        original={(m.participant,m.arm,m.assigned_key) for m in self.mornings}
        if len(original)!=len(self.mornings) or original!=self.original_assignments:
            raise ValueError("Every original assignment needs a retained row.")
        participants={p for p,a,k in original}
        counts=Counter((p,a) for p,a,k in original)
        if (len(participants)<50 or any(a not in ARMS for p,a,k in original)
                or any(counts[p,a]<10 for p in participants for a in ARMS)):
            return False
        if not (self.assigned_blind_matched_policy_and_reference_verified and self.missing_data_plan_and_within_person_analysis_verified):
            return False
        groups={(p,a):[] for p,a in counts}
        for m in self.mornings:
            groups[m.participant,m.arm].append(m)
        def mean(arm,metric):
            return fmean(fmean(metric(m) for m in groups[p,arm]) for p in participants)
        delta=mean("causal",Morning.target)-mean("matched",Morning.target)
        late=mean("causal",Morning.late)-mean("matched",Morning.late)
        sleep=self.completed_mean_sleep_minutes_all_assigned
        return (delta>=.15-1e-12 and 0<self.effect_lower95<=delta and late<=.01+1e-12
                and {'causal','fixed'}<=sleep.keys() and 0<sleep["fixed"]<=1440 and 0<sleep["causal"]<=1440
                and sleep["fixed"]-sleep["causal"]<=10)

    def objective_benefit(self):
        return (self.objective_prespecified_five_minute_test_verified and self.objective_vigilance_standard_improvement>=.20
                and 0<self.objective_vigilance_lower95<=self.objective_vigilance_standard_improvement)


def score(rows,trial, *, trial_matches_adhered_room_setup=False, qualified_comparable_nonstage_dawn_benefit=False,
          ordinary_fixed_paid_repeat_verified=False):
    paid={q:{r.home for r in rows if r.quarter==q and r.passed()} for q in QUARTERS}
    room={q:{r.home for r in rows if r.quarter==q and r.adhered_sensor_and_room_actuation_verified and r.passed()} for q in QUARTERS}
    active=all(len(paid[q])>=1000 for q in QUARTERS)
    stage=active and trial is not None and trial.passed()
    strong=stage and trial.objective_benefit()
    dawn=not strong and qualified_comparable_nonstage_dawn_benefit
    return dict(active=active,verified_stage=stage,objective=strong,
                patch_room=stage and trial_matches_adhered_room_setup and all(len(room[q])>=1000 for q in QUARTERS),
                ordered_dawn=dawn,ordered_fixed=not strong and not dawn and ordinary_fixed_paid_repeat_verified)
