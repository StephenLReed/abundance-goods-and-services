"""Observational scoring for separately authorized infant-support services."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import product

QUARTERS={2,4}
PHYSICAL={"feeding","changing"}


@dataclass(frozen=True)
class Session:
    key: str
    home: str
    day: date
    paid_eligible_infant_and_capable_caregiver_onsite: bool
    actual_independent_scope_and_responsibility_verified: bool
    original_h: Fraction
    monitored_h: Fraction
    event_free_observed_h: Fraction
    verified_actionable_opportunities: int
    independent_correct_detections: int
    confirmed_acknowledged_and_timely_adult_response: int
    false_alerts: int
    unresolved_critical_harm_or_response: bool

    def __post_init__(self):
        if (not 0<=self.event_free_observed_h<=self.monitored_h<=self.original_h
                or not 0<=self.confirmed_acknowledged_and_timely_adult_response<=self.independent_correct_detections
                <=self.verified_actionable_opportunities or self.false_alerts<0):
            raise ValueError("Preserve nested original time, event, alert and actual adult-response denominators.")

    def paid_use(self):
        return (self.paid_eligible_infant_and_capable_caregiver_onsite
                and self.actual_independent_scope_and_responsibility_verified
                and self.monitored_h>0 and not self.unresolved_critical_harm_or_response)


@dataclass(frozen=True)
class Monitoring:
    provider: str
    quarter: int
    original_session_ids: frozenset[str]
    sessions: tuple[Session,...]
    original_audit_ids: frozenset[str]
    audit: tuple[Session,...]
    independent_genuine_field_scope_law_and_timestamps_verified: bool

    def __post_init__(self):
        for rows,keys in ((self.sessions,self.original_session_ids),(self.audit,self.original_audit_ids)):
            if len(rows)!=len(keys) or {s.key for s in rows}!=keys:
                raise ValueError("Retain eligible original sessions, unavailable periods and independently frozen audit IDs.")
            if any(s.day.year!=2036 or (s.day.month-1)//3+1!=self.quarter for s in rows):
                raise ValueError("Use the original provider-quarter clocks.")
        by={s.key:s for s in self.sessions}
        if any(by.get(x.key)!=x for x in self.audit):
            raise ValueError("The sample must audit original actual eligible sessions.")

    def qualifying(self):
        def n(attribute):
            return sum(getattr(s,attribute) for s in self.audit)
        eligible=(self.independent_genuine_field_scope_law_and_timestamps_verified
                  and len(self.audit)>=200 and all(s.paid_eligible_infant_and_capable_caregiver_onsite
                      and s.actual_independent_scope_and_responsibility_verified for s in self.audit)
                  and not any(s.unresolved_critical_harm_or_response for s in self.sessions)
                  and n("verified_actionable_opportunities")>=50 and n("event_free_observed_h")>=100
                  and 50*n("monitored_h")>=49*n("original_h")
                  and 10*n("independent_correct_detections")>=9*n("verified_actionable_opportunities")
                  and 10*n("confirmed_acknowledged_and_timely_adult_response")>=9*n("independent_correct_detections")
                  and 50*n("false_alerts")<=n("event_free_observed_h"))
        if not eligible:
            return set()
        by_home={}
        for s in self.sessions:
            if s.paid_use():
                by_home[s.home]=by_home.get(s.home,0)+1
        return {h for h,n_sessions in by_home.items() if n_sessions>=4}


@dataclass(frozen=True)
class PhysicalTask:
    key: str
    family: str
    independent_intended_scope_and_complete_first_accepted_task: bool
    machine_performed_all_actual_eligible_task: bool
    unresolved_critical_harm_or_response: bool

    def accepted(self, require_machine=True):
        return (self.independent_intended_scope_and_complete_first_accepted_task and not self.unresolved_critical_harm_or_response
                and (not require_machine or self.machine_performed_all_actual_eligible_task))


@dataclass(frozen=True)
class Observation:
    key: str
    day: date
    original_eligible_signed_and_physically_occupied_home: bool
    qualified_onsite_caregiver_can_intervene: bool
    no_capable_caregiver_on_private_premises: bool
    lawful_responsibility_and_approved_runtime_response_verified: bool
    actual_original_active_scope_completed_timely: bool
    duration_min: Fraction
    original_task_ids: frozenset[str]
    tasks: tuple[PhysicalTask,...]
    unresolved_critical_harm_or_response: bool

    def __post_init__(self):
        if len(self.tasks)!=len(self.original_task_ids) or {t.key for t in self.tasks}!=self.original_task_ids:
            raise ValueError("Retain all independently defined original task lines, including failures.")
        if any(t.family not in PHYSICAL for t in self.tasks) or self.duration_min<0:
            raise ValueError("Use the original support and physical scopes.")

    def critical(self):
        return self.unresolved_critical_harm_or_response or any(t.unresolved_critical_harm_or_response for t in self.tasks)


@dataclass(frozen=True)
class Home:
    key: str
    state: str
    independent_occupied_paid_eligible_us_and_original_protocol: bool
    original_episodes: frozenset[str]
    episodes: tuple[Observation,...]

    def __post_init__(self):
        if len(self.episodes)!=len(self.original_episodes) or {r.key for r in self.episodes}!=self.original_episodes:
            raise ValueError("Retain all independently precommitted original support episodes.")


@dataclass(frozen=True)
class Field:
    homes: tuple[Home,...]
    original_home_ids: frozenset[str]
    start: date
    independent_regulatory_care_and_attributable_evidence_verified: bool

    def __post_init__(self):
        if len(self.homes)!=len(self.original_home_ids) or {h.key for h in self.homes}!=self.original_home_ids:
            raise ValueError("Retain the originally enrolled paid household frame.")
        if (self.start.year!=2036 or (date(2036,12,31)-self.start).days<89
                or any(not 0<=(x.day-self.start).days<90 for h in self.homes for x in h.episodes)):
            raise ValueError("Use the frozen 90-day 2036 observation interval.")

    def timed(self,episodes, fn):
        done=[e for e in episodes if fn(e)]
        return (len(episodes)>=20 and 20*len(done)>=19*len(episodes)
                and {(e.day-self.start).days//30 for e in done}=={0,1,2})

    def safe(self):
        return (self.independent_regulatory_care_and_attributable_evidence_verified
                and not any(e.critical() for h in self.homes for e in h.episodes))

    def supervised(self,family):
        if not self.safe():
            return set()
        result=set()
        for h in self.homes:
            scope=[e for e in h.episodes if any(t.family==family for t in e.tasks)]
            def passes(e):
                return (e.original_eligible_signed_and_physically_occupied_home and e.qualified_onsite_caregiver_can_intervene
                        and e.lawful_responsibility_and_approved_runtime_response_verified
                        and e.actual_original_active_scope_completed_timely and all(t.accepted() for t in e.tasks if t.family==family))
            if h.independent_occupied_paid_eligible_us_and_original_protocol and self.timed(scope,passes):
                result.add(h.key)
        return result

    def duty(self, no_onsite, physical):
        if not self.safe():
            return False
        qualified=[]
        for h in self.homes:
            def passes(e):
                return (e.original_eligible_signed_and_physically_occupied_home and e.duration_min>=60
                        and (e.no_capable_caregiver_on_private_premises and not e.qualified_onsite_caregiver_can_intervene
                             if no_onsite else e.qualified_onsite_caregiver_can_intervene)
                        and e.lawful_responsibility_and_approved_runtime_response_verified
                        and e.actual_original_active_scope_completed_timely)
            if not h.independent_occupied_paid_eligible_us_and_original_protocol or not self.timed(h.episodes,passes):
                continue
            if physical:
                for family in PHYSICAL:
                    pairs=[(e,t) for e in h.episodes for t in e.tasks if t.family==family]
                    if len(pairs)<5 or 20*sum(passes(e) and t.accepted(require_machine=no_onsite) for e,t in pairs)<19*len(pairs):
                        break
                else:
                    qualified.append(h)
            else:
                qualified.append(h)
        return len(qualified)>=5 and len({h.state for h in qualified if h.state})>=2


def score(monitoring, *, providers, supervised_field, no_onsite_field, staffed_alternative=None, fixture_alternative=None):
    monitoring=list(monitoring)
    if len(providers)!=2 or len(monitoring)!=4 or {(g.provider,g.quarter) for g in monitoring}!=set(product(providers,QUARTERS)):
        raise ValueError("Use original independently paid providers and both quarters.")
    audited={(g.provider,g.quarter):g.qualifying() for g in monitoring}
    monitor=all(len(ids)>=1000 for ids in audited.values()) and all(
        len(set.union(*(h for (_,p),h in audited.items() if p==q)))>=10000 for q in QUARTERS)
    feeding=supervised_field.supervised("feeding")
    changing=supervised_field.supervised("changing")
    joint=len(feeding)>=5 and len(changing)>=5
    solo=no_onsite_field.duty(True,False)
    full=monitor and joint and solo and no_onsite_field.duty(True,True)
    staffed=monitor and not full and staffed_alternative is not None and staffed_alternative.duty(False,True)
    fixture=monitor and not full and not staffed and fixture_alternative is not None and fixture_alternative.duty(False,True)
    return dict(monitoring=monitor,supervised_feeding=len(feeding)>=5,supervised_changing=len(changing)>=5,
                supervised_both=joint,same_five_homes=len(feeding&changing)>=5,no_onsite_recognized=solo,
                full=full,ordered_staffed=staffed,ordered_fixture=fixture)
