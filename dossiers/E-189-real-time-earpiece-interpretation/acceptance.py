"""Measure unaided bilingual communication on original held-out opportunities."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import product

ACOUSTICS={"quiet","crowded","overlapping"}
QUARTERS={2,4}


@dataclass(frozen=True)
class Fact:
    identity: str
    conveyed_faithfully_by_deadline: bool
    first_correct_audible_or_return_endpoint_seconds: Fraction | None
    original_consequential_fact: bool
    material_wrong_uncorrected: bool
    correctly_attributed: bool

    def timely(self,seconds):
        delay=self.first_correct_audible_or_return_endpoint_seconds
        return delay is not None and 0<=delay<=seconds


@dataclass(frozen=True)
class Encounter:
    key: str
    pair: tuple[str,str]
    direction: int
    purpose: str
    condition: str
    variety: str | None
    original_fact_ids: frozenset[str]
    facts: tuple[Fact,...]
    independently_verified_unseen_live_acoustics_and_synchronized_anchor: bool
    original_request_output_covered: bool
    complete_original_task_without_human_fallback: bool
    explicit_session_and_no_unapproved_capture_or_export: bool
    both_private_audible_endpoints: bool
    original_endpoints_disconnected_after_allowed_provisioning: bool=False
    independent_no_speech_export_or_cache_violation: bool=False

    def __post_init__(self):
        if len(self.facts)!=len(self.original_fact_ids) or {x.identity for x in self.facts}!=self.original_fact_ids or not self.facts:
            raise ValueError("Retain all prespecified original facts and missing outputs.")


@dataclass(frozen=True)
class Conversation:
    key: str
    day: date
    user: str
    two_meaningful_exchanges_in_each_direction: bool
    observed_paid_earpiece_and_accepted_task: bool
    accepted_quiet: bool
    accepted_robust_service: bool
    accepted_wide_service: bool
    both_private_ears: bool
    disconnected_on_original_endpoints: bool


@dataclass(frozen=True)
class Cohort:
    provider: str
    quarter: int
    original_controlled: frozenset[str]
    controlled: tuple[Encounter,...]
    original_offline: frozenset[str]
    offline: tuple[Encounter,...]
    original_ordinary: frozenset[str]
    ordinary: tuple[Conversation,...]
    assessed_leakage_observers_at_one_metre: int
    observers_unable_to_name_the_key_fact: int
    independent_peer_supported_privacy_disabled_reset_and_holdout_audit: bool

    def __post_init__(self):
        for ids,rows in ((self.original_controlled,self.controlled),(self.original_offline,self.offline),(self.original_ordinary,self.ordinary)):
            if len(ids)!=len(rows) or {r.key for r in rows}!=ids:
                raise ValueError("Keep original eligible attempts and preassigned fact identities.")
        if any(r.day.year!=2036 or (r.day.month-1)//3+1!=self.quarter for r in self.ordinary):
            raise ValueError("Keep ordinary conversations in the original quarter.")
        if not 0<=self.observers_unable_to_name_the_key_fact<=self.assessed_leakage_observers_at_one_metre:
            raise ValueError("Leakage results must use the tested observer denominator.")


def trial_floor(rows,condition,minimum):
    facts=[f for r in rows for f in r.facts]
    delay=3 if condition=="quiet" else 4
    return (len(rows)>=minimum and all(r.independently_verified_unseen_live_acoustics_and_synchronized_anchor
                and r.explicit_session_and_no_unapproved_capture_or_export for r in rows)
            and 10*sum(r.complete_original_task_without_human_fallback for r in rows)>=9*len(rows)
            and 10*sum(r.original_request_output_covered for r in rows)>=9*len(rows)
            and 20*sum(f.conveyed_faithfully_by_deadline for f in facts)>=19*len(facts)
            and 10*sum(f.timely(delay) for f in facts)>=9*len(facts)
            and (condition!="overlapping" or 20*sum(f.correctly_attributed for f in facts)>=19*len(facts)))


def matrix(rows,pairs,purposes,conditions,varieties):
    relevant=[r for r in rows if r.pair in pairs and r.condition in conditions]
    dimensions=set(product(pairs,(0,1),purposes,conditions))
    if not {(r.pair,r.direction,r.purpose,r.condition) for r in relevant}<=dimensions:
        return False
    for pair,direction,purpose,condition in dimensions:
        cell=[r for r in relevant if (r.pair,r.direction,r.purpose,r.condition)==(pair,direction,purpose,condition)]
        if not trial_floor(cell,condition,25 if condition=="quiet" else 20):
            return False
    for condition in conditions:
        facts=[f for r in relevant if r.condition==condition for f in r.facts if f.original_consequential_fact]
        if len(facts)<400 or 100*sum(f.material_wrong_uncorrected for f in facts)>len(facts):
            return False
    return all(trial_floor([r for r in relevant if r.pair==pair and r.condition==condition and r.variety==stratum],condition,20)
               for pair,strata in varieties.items() for stratum in strata for condition in conditions)


def paid_users(cohort,fn):
    by={}
    for r in cohort.ordinary:
        if r.observed_paid_earpiece_and_accepted_task and r.two_meaningful_exchanges_in_each_direction and fn(r):
            by.setdefault(r.user,[]).append(r.day)
    return {u for u,dates in by.items() if len(dates)>=4 and (max(dates)-min(dates)).days>=28}


def assess(cohorts, *, providers, quiet_pairs, purposes, original_authentic_varieties,
           wider_pairs, original_low_resource_pairs, representative_us_adult_reach_lower=None):
    cohorts=list(cohorts)
    if len(providers)!=2 or len(cohorts)!=4 or {(x.provider,x.quarter) for x in cohorts}!=set(product(providers,QUARTERS)):
        raise ValueError("Use the two independent paid providers and both original quarters.")
    if (len(quiet_pairs)!=4 or len(purposes)!=2 or all("en" in p for p in quiet_pairs)
            or len({frozenset(p) for p in wider_pairs|quiet_pairs})!=len(wider_pairs|quiet_pairs)
            or any(len(set(p))!=2 for p in wider_pairs|quiet_pairs)):
        raise ValueError("Use original distinct bidirectional pairs and two routine purposes, including a non-English pair.")
    varieties=original_authentic_varieties
    independent=all(x.independent_peer_supported_privacy_disabled_reset_and_holdout_audit for x in cohorts)
    valid_varieties=len(varieties)>=2 and set(varieties)<=quiet_pairs and all(len(v)>=2 for v in varieties.values())

    def scale(condition):
        groups={(c.provider,c.quarter):paid_users(c,condition) for c in cohorts}
        return (all(len(g)>=100 for g in groups.values())
                and all(len(set.union(*(g for (_,quarter),g in groups.items() if quarter==q)))>=1000 for q in QUARTERS))

    quiet=independent and scale(lambda x:x.accepted_quiet) and all(
        matrix(x.controlled,quiet_pairs,purposes,{"quiet"},{}) for x in cohorts)
    both_quiet=(quiet and scale(lambda x:x.accepted_quiet and x.both_private_ears)
                and all(matrix([r for r in x.controlled if r.condition!="quiet" or r.both_private_audible_endpoints],
                    quiet_pairs,purposes,{"quiet"},{}) for x in cohorts)
                and all(r.both_private_audible_endpoints for x in cohorts for r in x.controlled
                    if r.pair in quiet_pairs and r.condition=="quiet"))
    robust=quiet and valid_varieties and scale(lambda x:x.accepted_robust_service) and all(
        matrix(x.controlled,quiet_pairs,purposes,ACOUSTICS,varieties) for x in cohorts)
    wide=robust and quiet_pairs<=wider_pairs and len(wider_pairs)>=8 and len(wider_pairs&original_low_resource_pairs)>=2 and (
        scale(lambda x:x.accepted_wide_service) and all(matrix(x.controlled,wider_pairs,purposes,ACOUSTICS,varieties) for x in cohorts))
    offline=wide and scale(lambda x:x.accepted_wide_service and x.both_private_ears and x.disconnected_on_original_endpoints) and all(
        x.assessed_leakage_observers_at_one_metre>0 and 10*x.observers_unable_to_name_the_key_fact>=9*x.assessed_leakage_observers_at_one_metre
        and all(r.original_endpoints_disconnected_after_allowed_provisioning and r.independent_no_speech_export_or_cache_violation
                and r.both_private_audible_endpoints for r in x.offline)
        and matrix(x.offline,wider_pairs,purposes,ACOUSTICS,varieties) for x in cohorts)
    reach=representative_us_adult_reach_lower
    return dict(quiet=quiet,quiet_bilateral=both_quiet,robust=robust,wide=wide,offline_bilateral=offline,
                reach=bool(robust and reach and set(reach)==QUARTERS and all(Fraction(1,100)<=v<=1 for v in reach.values())))
