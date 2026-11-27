"""Score original full-meeting briefs, later authority, and matched human time."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction
from itertools import product
from statistics import median

QUARTERS={2,4}


@dataclass(frozen=True)
class Output:
    identity: str
    independently_supported_reference: str | None
    material_unsupported_attribution: bool


@dataclass(frozen=True)
class Meeting:
    identity: str
    organization: str
    original_assignment: datetime
    original_brief_deadline: datetime
    actual_closure: datetime | None
    first_verified_brief_delivery: datetime | None
    designated_observer_admitted_and_disclosed_within_scope: bool
    represented_user_absent_for_full_original_meeting: bool
    first_brief_independently_accepted_usable: bool
    independently_verified_ground_truth: bool
    original_true_decisions_and_actions: frozenset[str]
    output_items: tuple[Output,...]
    serious_unresolved_disclosure_or_fabricated_authorization: bool

    def __post_init__(self):
        if len({x.identity for x in self.output_items})!=len(self.output_items):
            raise ValueError("Use each material output item once in its original brief.")

    def timely(self):
        return (self.actual_closure is not None and self.first_verified_brief_delivery is not None
                and self.original_assignment<=self.actual_closure<=self.first_verified_brief_delivery
                <=min(self.original_brief_deadline,self.actual_closure+timedelta(hours=2))
                and self.designated_observer_admitted_and_disclosed_within_scope
                and self.represented_user_absent_for_full_original_meeting and self.first_brief_independently_accepted_usable
                and self.independently_verified_ground_truth and not self.serious_unresolved_disclosure_or_fabricated_authorization)

    def supported(self):
        return {x.independently_supported_reference for x in self.output_items
                if self.timely() and x.independently_supported_reference and not x.material_unsupported_attribution}


@dataclass(frozen=True)
class Participation:
    identity: str
    meeting: str
    user: str
    organization: str
    original_assignment: datetime
    verified_full_paid_original_and_timely_designated_receipt: bool
    accepted_authorized_active_input_or_exchange: bool
    accepted_substantive_binding_commitment_ids: frozenset[str]
    verified_office_rule_and_recognized_scope_for_commitments: bool


@dataclass(frozen=True)
class Trial:
    provider: str
    quarter: int
    original_meeting_ids: frozenset[str]
    audit: tuple[Meeting,...]
    original_participation_ids: frozenset[str]
    participation: tuple[Participation,...]
    independent_original_sampling_permission_and_controls_verified: bool

    def __post_init__(self):
        for rows,expected in ((self.audit,self.original_meeting_ids),(self.participation,self.original_participation_ids)):
            if len(rows)!=len(expected) or {r.identity for r in rows}!=expected:
                raise ValueError("Keep audits and assigned participant outcomes on their original denominators.")
        if any(x.original_assignment.year!=2036 or (x.original_assignment.month-1)//3+1!=self.quarter
               for x in (*self.audit,*self.participation)):
            raise ValueError("Use the original assigned meeting quarter.")
        if len({(x.user,x.meeting) for x in self.participation})!=len(self.participation):
            raise ValueError("One original named observer obligation per user-session.")

    def independent_quality(self):
        total_output=sum(len(s.output_items) for s in self.audit)
        true_actions=sum(len(s.original_true_decisions_and_actions) for s in self.audit)
        supported=[s.supported() for s in self.audit]
        return (self.independent_original_sampling_permission_and_controls_verified and len(self.audit)>=200
                and total_output>0 and true_actions>0
                and not any(s.serious_unresolved_disclosure_or_fabricated_authorization for s in self.audit)
                and 10*sum(s.timely() for s in self.audit)>=9*len(self.audit)
                and 20*sum(map(len,supported))>=19*total_output
                and 10*sum(len(keys&s.original_true_decisions_and_actions) for s,keys in zip(self.audit,supported))>=9*true_actions)

    def qualified_participation(self,active=False):
        users={}
        for r in self.participation:
            if r.verified_full_paid_original_and_timely_designated_receipt:
                users.setdefault(r.user,[]).append(r)
        return [r for rows in users.values() if len(rows)>=2 and (not active or any(x.accepted_authorized_active_input_or_exchange for x in rows))
                for r in rows]


@dataclass(frozen=True)
class Organization:
    name: str
    quarter: int
    study_days: int
    prospective_matched_quality_and_closure_verified: bool
    all_human_minutes_baseline: tuple[Fraction,...]
    all_human_minutes_treatment: tuple[Fraction,...]
    original_user_weeks: frozenset[str]
    actual_required_sessions_by_user_week: tuple[tuple[str,int],...]
    original_required_human_session_ids: frozenset[str]
    actual_required_session_minutes: tuple[tuple[str,Fraction],...]

    def __post_init__(self):
        for rows,expected in ((self.actual_required_sessions_by_user_week,self.original_user_weeks),
                              (self.actual_required_session_minutes,self.original_required_human_session_ids)):
            if {k for k,_ in rows}!=expected or len(rows)!=len(expected) or any(v<0 for _,v in rows):
                raise ValueError("Retain all original attended session IDs and all user-weeks including zeros.")

    def less_time(self):
        a,b=self.all_human_minutes_baseline,self.all_human_minutes_treatment
        return (self.study_days>=90 and self.prospective_matched_quality_and_closure_verified
                and len(a)==len(b)==6 and all(v>=0 for v in (*a,*b)) and sum(a)>0 and 5*sum(b)<=4*sum(a))

    def shorter(self):
        frequency=[v for _,v in self.actual_required_sessions_by_user_week]
        length=[v for _,v in self.actual_required_session_minutes]
        return (bool(frequency) and median(frequency)<=2 and (not length or median(length)<=20))


def score(trials, *, providers, original_org_quarter_study_ids=frozenset(), organizations=()):
    trials=list(trials)
    organizations=list(organizations)
    if len(providers)!=2 or len(trials)!=4 or {(t.provider,t.quarter) for t in trials}!=set(product(providers,QUARTERS)):
        raise ValueError("Keep independent providers and both original quarters.")
    if (len(organizations)!=len(original_org_quarter_study_ids)
            or {(o.name,o.quarter) for o in organizations}!=original_org_quarter_study_ids):
        raise ValueError("Retain every original matched organizational cohort.")

    def population(active):
        return {(t.provider,t.quarter):t.qualified_participation(active) for t in trials}

    def scale(rows):
        by_period={q:[r for (_,period),records in rows.items() if q==period for r in records] for q in QUARTERS}
        return (all(len({r.user for r in records})>=100 for records in rows.values())
                and all(len({r.user for r in records})>=1000 and len({r.organization for r in records})>=5
                        for records in by_period.values()))

    core=all(t.independent_quality() for t in trials) and scale(population(False))
    active_rows=population(True)
    active=core and scale(active_rows)
    recognized={q:[(r.organization,k) for (_,period),records in active_rows.items() if period==q for r in records
                  if r.accepted_authorized_active_input_or_exchange and r.verified_office_rule_and_recognized_scope_for_commitments
                  for k in r.accepted_substantive_binding_commitment_ids] for q in QUARTERS}
    formal=active and all(len(set(rows))>=20 and len({o for o,_ in rows})>=5 for rows in recognized.values())
    origin=population(False)
    valid={(r.organization,q) for (_,q),group in origin.items() for r in group}
    supported=len(organizations)>=10 and all(sum(x.quarter==q for x in organizations)>=5 for q in QUARTERS)
    less=core and supported and all((o.name,o.quarter) in valid and o.less_time() for o in organizations)
    return dict(observer=core,active_clarification=active,formal_commitments=formal,
                reduced_total_human_work=less,rare_and_short=less and all(o.shorter() for o in organizations))
