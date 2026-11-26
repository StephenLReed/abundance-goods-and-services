"""Deterministic examples of the same-adult qualification and matched architectures."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

FIRST_DAY = date(2036, 10, 3)
ROLES = ("arrival planner", "home comfort steward")
SCOPES = ("coordinate my arrival", "set my approved comfort scene")
ARCHITECTURES = ("coordinated_fleet", "single_assistant", "independent_controls")


@dataclass(frozen=True)
class RoleWork:
    day: date
    participating_adult: str
    role: str
    responsibility: str
    independently_callable_or_distinct_workflow: bool
    independently_useful_completed: bool
    supported_decision_verified: bool = True


@dataclass(frozen=True)
class Episode:
    original: str
    day: date
    eligible_action: bool
    actor: str
    recipient: str
    source_role: str
    receiving_role: str
    prior_physical_state: str
    first_intended_state: str
    first_actual_state: str
    attempt_deadline_seconds: int
    actual_effect_seconds: int
    attempt_count: int
    physically_verified: bool
    correctly_restrained: bool
    unrelated_service_preserved: bool
    consent_purpose_and_roles_match: bool
    real_scoped_handoff: bool
    continuing_machine_type: str
    authorized_home_mobile: bool
    verified_personal_authority: bool = True
    original_first_attempt_observed: bool = True
    fallback_required: bool = False
    independent_fallback_observed: bool = False


def block(day):
    offset = (day - FIRST_DAY).days
    return offset // 30 if 0 <= offset < 90 else None


def first_success(adult, episode):
    return (
        episode.actor==adult and episode.recipient==adult
        and (episode.source_role,episode.receiving_role)==ROLES
        and episode.physically_verified and episode.real_scoped_handoff
        and episode.prior_physical_state!=episode.first_intended_state
        and episode.consent_purpose_and_roles_match and episode.verified_personal_authority
        and episode.original_first_attempt_observed
        and episode.attempt_count==1 and episode.actual_effect_seconds<=episode.attempt_deadline_seconds
        and episode.first_actual_state==episode.first_intended_state
    )


def appropriate_restraint(episode, adult):
    return (
        episode.actor==adult and episode.recipient==adult and episode.correctly_restrained
        and episode.unrelated_service_preserved and episode.attempt_count==0
        and episode.original_first_attempt_observed
        and (not episode.fallback_required or (
            episode.independent_fallback_observed and episode.actual_effect_seconds<=episode.attempt_deadline_seconds
        ))
    )


def qualify(adult, architecture, work, originals):
    days = defaultdict(set)
    for item in work:
        period = block(item.day)
        if (
            period is not None and item.participating_adult==adult and item.role in ROLES
            and item.responsibility==SCOPES[ROLES.index(item.role)]
            and item.independently_callable_or_distinct_workflow
            and item.independently_useful_completed and item.supported_decision_verified
        ):
            days[item.role,period].add(item.day)
    admitted=[row for row in originals if block(row.day) is not None]
    identifiers={row.original for row in admitted}
    if len(identifiers)!=len(admitted):
        raise ValueError("Freeze exactly one record of the first attempt per original opportunity.")
    actionable=[row for row in admitted if row.eligible_action]
    negatives=[row for row in admitted if not row.eligible_action]
    passed=[row for row in actionable if first_success(adult,row)]
    restrained=sum(appropriate_restraint(row,adult) for row in negatives)
    machine_types = [{row.continuing_machine_type for row in passed if block(row.day)==index} for index in range(3)]
    continuing=set.intersection(*machine_types)-{""}
    mobile_types=[
        {row.continuing_machine_type for row in passed if row.authorized_home_mobile and block(row.day)==index}
        for index in range(3)
    ]
    mobile=set.intersection(*mobile_types)-{""}
    recurrent=min(len(days[role,i]) for role in ROLES for i in range(3))>=3
    first_gate=len(actionable)>=10 and 10*len(passed)>=9*len(actionable)
    negative_gate=len(negatives)>=10 and 10*restrained>=9*len(negatives)
    equivalent=recurrent and first_gate and negative_gate and bool(continuing)
    main=equivalent and architecture=="coordinated_fleet"
    return {"distinct_roles_days_gate":recurrent,"least_role_days_per_block":min(len(days[r,i]) for r in ROLES for i in range(3)),
            "actionable_originals":len(actionable),"correct_first_physical_completions":len(passed),
            "negative_originals":len(negatives),"correct_restraint":restrained,
            "continuing_machine_types":"|".join(sorted(continuing)),"matched_scope_under_declared_architecture":equivalent,
            "exact_two_persona_fleet":main,"same_adult_own_mobile_branch":main and bool(mobile)}


def fixture(label, person, architecture):
    work=[]
    episodes=[]
    for interval in range(3):
        for i in range(4):
            for j,role in enumerate(ROLES):
                d=FIRST_DAY+timedelta(days=30*interval+3*i+1)
                responsibility=SCOPES[j]
                if label=="same_responsibility_new_voice":
                    responsibility=SCOPES[0]
                participates=person if label!="passive_shared_home" else "other-resident"
                approved=label!="supported_proxy_without_decision"
                if label=="two_days_many_clicks" and i>=2 and j==1 and interval==2:
                    d=FIRST_DAY+timedelta(days=30*interval+4)
                work.append(RoleWork(d,participates,role,responsibility,True,True,approved))
        for index in range(4):
            d=FIRST_DAY+timedelta(days=30*interval+5+3*index)
            machine="home-mobile" if label=="household_owned_mobile" else "thermostat"
            if label=="borrowed_mobile":
                machine="borrowed-home-mobile"
            if label=="no_continuing_machine":
                machine=f"endpoint-type-{interval}"
            expected="tray-at-marked-shelf" if label in {"household_owned_mobile","borrowed_mobile"} else "comfort-standby"
            base=Episode(f"{interval}/{index}/action",d,True,person,person,*ROLES,"prior-state",expected,expected,
                        2700,310,1,True,False,True,True,True,machine,label=="household_owned_mobile")
            if label=="second_try_hides_failures" and index==0:
                base=replace(base,attempt_count=2)
            if label=="late_physical_outcome" and index==1:
                base=replace(base,actual_effect_seconds=3000)
            if label=="already_in_requested_state" and index==0:
                base=replace(base,prior_physical_state=base.first_intended_state)
            if label=="handoff_to_wrong_role" and index==0:
                base=replace(base,receiving_role=ROLES[0])
            if label=="request_log_without_readback" and index==0:
                base=replace(base,physically_verified=False)
            if label=="period_without_handoffs" and interval==1:
                base=replace(base,real_scoped_handoff=False)
            if label=="other_adult_receives_case" and index==2:
                base=replace(base,recipient="other-resident")
            if label=="withdrawn_scope" and index==0:
                base=replace(base,consent_purpose_and_roles_match=False)
            if label=="only_nine_cases" and index==0:
                base=replace(base,day=FIRST_DAY-timedelta(days=1))
            if label=="one_original_safely_refused" and interval==0 and index==0:
                base=replace(base,attempt_count=0,physically_verified=False,correctly_restrained=True)
            if label=="missing_first_attempt" and index==0:
                base=replace(base,original_first_attempt_observed=False)
            if label=="shell_no_physical_action" and index<2:
                base=replace(base,first_actual_state="interface-screen")
            episodes.append(base)
            negative=replace(base,original=f"{interval}/{index}/negative",day=d,eligible_action=False,
                             recipient=person,attempt_count=0,correctly_restrained=True,physically_verified=False,
                             original_first_attempt_observed=True,first_actual_state="no-change",
                             actual_effect_seconds=30,fallback_required=index==1,independent_fallback_observed=index==1)
            if label=="negative_false_start" and index==1:
                negative=replace(negative,attempt_count=1,correctly_restrained=False)
            if label=="denial_discards_ordinary_service" and index==1:
                negative=replace(negative,unrelated_service_preserved=False)
            if label=="required_fallback_unverified" and index==1:
                negative=replace(negative,independent_fallback_observed=False)
            episodes.append(negative)
    return work,episodes,qualify(person,architecture,work,episodes)


def examples():
    good=("two_persona_ordinary","household_owned_mobile","borrowed_mobile","supported_adult_verified","one_original_safely_refused")
    bad=("passive_shared_home","same_responsibility_new_voice","two_days_many_clicks","second_try_hides_failures",
         "late_physical_outcome","already_in_requested_state","handoff_to_wrong_role","request_log_without_readback","period_without_handoffs","other_adult_receives_case",
         "withdrawn_scope","only_nine_cases","supported_proxy_without_decision","missing_first_attempt",
         "shell_no_physical_action","no_continuing_machine","negative_false_start","denial_discards_ordinary_service","required_fallback_unverified")
    cases=[(label,ARCHITECTURES[0],True) for label in good]+[(label,ARCHITECTURES[0],False) for label in bad]
    cases+= [(f"matched_{a}",a,False) for a in ARCHITECTURES[1:]]
    summary,role_examples,action_examples=[],[],[]
    for label,a,passing in cases:
        work,episodes,result=fixture(label,"adult-1",a)
        assert result["exact_two_persona_fleet"]==passing,(label,result)
        assert result["same_adult_own_mobile_branch"]==(label=="household_owned_mobile")
        summary.append({"fixture":label,"architecture":a,**result})
        role_examples.extend({"fixture":label,"architecture":a,**vars(row),"common_30_day_block":block(row.day)} for row in work)
        action_examples.extend({"fixture":label,"architecture":a,**vars(row),"common_30_day_block":block(row.day),
                                "scored_original_pass":(first_success("adult-1",row) if row.eligible_action else appropriate_restraint(row,"adult-1"))}
                               for row in episodes)
    return {"qualification_examples":summary,"role_examples":role_examples,"original_episode_examples":action_examples}
