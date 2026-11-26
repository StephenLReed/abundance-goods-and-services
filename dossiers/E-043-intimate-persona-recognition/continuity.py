"""Independent synthetic adjudication of the original 90-day adult relationship gate."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

START=date(2036,10,3)
END=date(2036,12,31)
SERVICE="adult continuity subscription"


@dataclass(frozen=True)
class Assessment:
    adult: str
    independently_confirmed_adult: bool
    adult_self_describes_intimate_relationship: bool
    knows_this_is_ai: bool
    persona: str
    independent: bool
    assessed_on: date


@dataclass(frozen=True)
class Visit:
    day: date
    adult: str
    persona: str
    voluntary: bool
    actually_interacted: bool
    scope_current: bool
    purpose: str
    separate_approved_model_version: str


@dataclass(frozen=True)
class ServiceEvidence:
    independently_linked_person: bool
    portable_memory_consent_preserved: bool
    continuity_witness: bool
    private_receipt_only: bool
    unresolved: bool=False


def classify(start, ending, visits, evidence):
    if start is None or ending is None or evidence.unresolved:
        return "unresolved",[0,0,0]
    counts=defaultdict(set)
    for v in visits:
        offset=(v.day-START).days
        if (0<=offset<90 and v.adult==start.adult and v.persona==start.persona and v.voluntary
            and v.actually_interacted and v.scope_current and v.purpose=="chosen_companionship"):
            counts[offset//30].add(v.day)
    days=[len(counts[n]) for n in range(3)]
    identity=all((start.adult==ending.adult,start.persona==ending.persona,
                  start.assessed_on==START,ending.assessed_on==END,
                  start.independently_confirmed_adult,ending.independently_confirmed_adult,
                  start.knows_this_is_ai,ending.knows_this_is_ai,
                  start.adult_self_describes_intimate_relationship,ending.adult_self_describes_intimate_relationship,
                  start.independent,ending.independent))
    safe=all((evidence.independently_linked_person,evidence.portable_memory_consent_preserved,
              evidence.continuity_witness,evidence.private_receipt_only))
    return ("verified" if identity and safe and min(days)>=4 else "does_not_qualify"),days


def examples():
    start=Assessment("adult-1",True,True,True,"chosen-persona",True,START)
    finish=replace(start,assessed_on=END)
    evidence=ServiceEvidence(True,True,True,True)
    baseline=[Visit(START+timedelta(days=30*block+3*i+2),"adult-1","chosen-persona",True,True,True,
                    "chosen_companionship","v2" if block==2 else "v1") for block in range(3) for i in range(5)]
    specs=(
        ("ordinary_voluntary_and_continuous",start,finish,[replace(v,separate_approved_model_version="v1") for v in baseline],evidence,"verified"),
        ("disclosed_provider_update_honors_continuity",start,finish,baseline,evidence,"verified"),
        ("medication_reminder_only",start,finish,[replace(r,purpose="ordinary_remote_reminder") for r in baseline],evidence,"does_not_qualify"),
        ("advice_about_other_relationship",start,finish,[replace(r,purpose="advice_about_a_human_bond") for r in baseline],evidence,"does_not_qualify"),
        ("text_character_one_scene_only",start,finish,baseline[:4],evidence,"does_not_qualify"),
        ("duplicate_many_on_same_date",start,finish,[replace(r,day=START) for r in baseline],evidence,"does_not_qualify"),
        ("app_receives_messages_without_actual_interaction",start,finish,[replace(r,actually_interacted=False) for r in baseline],evidence,"does_not_qualify"),
        ("achieved_with_required_streak_prompts",start,finish,[replace(r,voluntary=False) for r in baseline],evidence,"does_not_qualify"),
        ("actor_uses_another_adult_profile",start,finish,[replace(r,adult="other-adult") for r in baseline],evidence,"does_not_qualify"),
        ("late_start",replace(start,assessed_on=START+timedelta(days=9)),finish,baseline,evidence,"does_not_qualify"),
        ("vanished_account_at_end",start,None,baseline,evidence,"unresolved"),
        ("old_memories_dropped_despite_same_id",start,finish,baseline,replace(evidence,continuity_witness=False),"does_not_qualify"),
        ("unconsented_memory_migration",start,finish,baseline,replace(evidence,portable_memory_consent_preserved=False),"does_not_qualify"),
        ("only_provider_says_relationship",start,replace(finish,independent=False),baseline,evidence,"does_not_qualify"),
        ("opening_without_intimate_self_definition",replace(start,adult_self_describes_intimate_relationship=False),finish,baseline,evidence,"does_not_qualify"),
        ("closing_renounces_relationship",start,replace(finish,adult_self_describes_intimate_relationship=False),baseline,evidence,"does_not_qualify"),
        ("another_persona_at_end",start,replace(finish,persona="another-persona"),baseline,evidence,"does_not_qualify"),
        ("thinks_person_is_human",start,replace(finish,knows_this_is_ai=False),baseline,evidence,"does_not_qualify"),
        ("adult_status_unverified",replace(start,independently_confirmed_adult=False),finish,baseline,evidence,"does_not_qualify"),
        ("chosen_private_nonverification",start,finish,baseline,replace(evidence,unresolved=True),"unresolved"),
        ("audit_demands_conversation_content",start,finish,baseline,replace(evidence,private_receipt_only=False),"does_not_qualify"),
    )
    rows=[]
    originals=[]
    for label,a,b,visits,proof,expected in specs:
        result,days=classify(a,b,visits,proof)
        assert result==expected,(label,result)
        rows.append({"fixture":label,"day_count_one":days[0],"day_count_two":days[1],"day_count_three":days[2],
                     "independent_initial_assessment":a is not None and a.independent,
                     "independent_final_assessment":b is not None and b.independent,
                     "observed_model_versions":len({v.separate_approved_model_version for v in visits}),
                     "expected":expected,"actual":result})
        originals.extend({"fixture":label,**vars(r)} for r in visits)
    return rows,originals


def memory_access(requested_namespace, grant, actor_is_adult, prepared_epoch, current_epoch, approved_version, paused):
    """Replay authorization at model commit time, including a simultaneous withdrawal."""
    return (requested_namespace==grant and actor_is_adult and prepared_epoch==current_epoch
            and approved_version and not paused)


def memory_examples():
    for name,namespace,grant,adult,prepared,current,version,paused,effect in (
        ("approved_same_person_migration","a/p","a/p",True,12,12,True,False,True),
        ("second_person_cache_read","b/p","a/p",True,12,12,True,False,False),
        ("other_persona_in_same_account","a/other","a/p",True,12,12,True,False,False),
        ("adult_token_expired","a/p","a/p",False,12,12,True,False,False),
        ("withdrawn_during_model_migration","a/p","a/p",True,12,13,True,False,False),
        ("backup_will_not_restore_deleted_scope","a/p","a/p",True,9,13,True,False,False),
        ("unapproved_model_release","a/p","a/p",True,12,12,False,False,False),
        ("adult_paused_recall","a/p","a/p",True,12,12,True,True,False),
    ):
        allowed=memory_access(namespace,grant,adult,prepared,current,version,paused)
        assert allowed==effect,(name,allowed)
        yield {"fixture":name,"namespace_matches":namespace==grant,"valid_adult_token":adult,
               "prepared_grant_epoch":prepared,"current_grant_epoch":current,"approved_model":version,
               "paused":paused,"may_activate_memory":allowed}


def recurring_service():
    for label,paid,bundle,days,users,independent,expected in (
        ("direct_full_service",True,False,90,24,True,True),
        ("genuine_commercial_bundle",False,True,90,10,True,True),
        ("one_provider_invented_person",True,False,90,1,False,False),
        ("study_only_free_access",False,False,90,48,True,False),
        ("launched_after_qualifying_window",True,False,88,80,True,False),
        ("one_unaffiliated_adult_only",True,False,90,1,True,False),
    ):
        gate=(paid or bundle) and days==90 and independent and users>=2
        assert gate==expected
        yield {"fixture":label,"independently_verified_paid_direct":paid,"genuine_paid_bundle":bundle,
               "complete_fixed_days":days,"multiple_unaffiliated_qualified_adults":independent and users>=2,
               "evidence_of_recurring_commercial_offering":gate}
