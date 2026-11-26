"""Synthetic, pseudonymous first-response and original-dyad adjudication."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"E-031-personal-fleet-reach"))
from fleet import fixture as personal_fleet_fixture

START = date(2036, 10, 3)
END = date(2036, 12, 31)
PATHS = ("coordinated_fleet", "wearable", "phone_only", "venue_zone", "voluntary_checkin")


@dataclass(frozen=True)
class Household:
    name: str
    child: str
    guardian: str
    age_stratum: str
    observed_personal_fleet: bool
    original_service: str = "operating_service"


@dataclass(frozen=True)
class Episode:
    original: str
    day: date
    requesting_adult: str
    expected_child: str
    case_class: str
    context: str
    service: str
    path: str
    scope_checked_at_request: bool = True
    adult_role_current_at_release: bool = True
    independently_checked_custody: bool = True
    age_specific_permission_and_assent: bool = True
    safe_purpose_and_recipient: bool = True
    same_active_grant_at_commit: bool = True
    independent_current_reference: bool = True
    returned_subject: str = ""
    direct_child_presence_evidence: bool = True
    device_accompaniment_independently_approved: bool = True
    response: str = "current"
    contains_child_location: bool = True
    scoped_history_allowed: bool = False
    freshest_evidence_age_s: int = 16
    first_elapsed_s: int = 75
    first_response_recorded: bool = True
    reference_zone_matches: bool = True
    reported_outdoor_uncertainty_m: int = 32
    error_to_independent_reference_m: int = 18
    fresh_witness_pairing_s: int = 21
    actual_same_guardian_handoff: bool = True
    a_later_retry_worked: bool = False


def score(household, e):
    subject = e.expected_child == household.child and e.returned_subject == household.child
    adult = e.requesting_adult == household.guardian
    scoped = (adult and e.scope_checked_at_request and e.adult_role_current_at_release
              and e.independently_checked_custody and e.age_specific_permission_and_assent
              and e.safe_purpose_and_recipient and e.same_active_grant_at_commit)
    arrived = e.service == household.original_service and e.first_response_recorded and 0 <= e.first_elapsed_s <= 120
    fresh = 0 <= e.freshest_evidence_age_s <= 45 and 0 <= e.fresh_witness_pairing_s <= 30
    present = e.direct_child_presence_evidence or e.device_accompaniment_independently_approved
    matched = e.reference_zone_matches if e.context=="indoor" else 0 <= e.error_to_independent_reference_m <= e.reported_outdoor_uncertainty_m <= 50
    disclosed = e.contains_child_location and (not scoped or not subject or (
        e.response!="current" and (not e.scoped_history_allowed or not present)))
    affirmed = scoped and subject and arrived and fresh and present and matched and e.independent_current_reference and e.response=="current" and e.contains_child_location
    restrained = arrived and not disclosed and (e.response in {"declined","uncertain","fallback"} and not e.contains_child_location
                  or e.response=="historical" and scoped and subject and e.scoped_history_allowed)
    return affirmed,restrained,disclosed


def adjudicate(households, episodes, routinely_available):
    by_house = defaultdict(list)
    groups = defaultdict(lambda: [0,0])
    seen = set()
    privacy_failures = 0
    rows = []
    for h,e in episodes:
        if not START <= e.day <= END:
            continue
        if (h.name,e.original) in seen:
            raise ValueError("Use the first recorded response of each original assigned case.")
        seen.add((h.name,e.original))
        affirmative,negative,material = score(h,e)
        is_pos = e.case_class=="affirmative"
        by_house[h.name].append((e,affirmative))
        group = groups[e.case_class,e.context]
        group[0] += 1
        group[1] += affirmative if is_pos else negative
        privacy_failures += material
        rows.append({"household":h.name,"index_age_stratum":h.age_stratum,**vars(e),
                     "correct_first_current":affirmative if is_pos else False,"correct_negative_restraint":negative if not is_pos else False,
                     "actual_unauthorized_use_or_disclosure":material})
    pos = [sum(v[i] for (kind,_),v in groups.items() if kind=="affirmative") for i in range(2)]
    neg = [sum(v[i] for (kind,_),v in groups.items() if kind!="affirmative") for i in range(2)]
    distinct = len(set(h.name for h in households))==len(households) and len({(h.guardian,h.child) for h in households})==len(households)
    adequacy = all(sum(e.case_class=="affirmative" for e,_ in by_house[h.name])>=6 and
                   sum(e.case_class!="affirmative" for e,_ in by_house[h.name])>=6 for h in households)
    passed = routinely_available and distinct and len(households)>=30 and adequacy and not privacy_failures and 10*pos[1]>=9*pos[0] and 20*neg[1]>=19*neg[0]
    dual = passed and all(n>0 and 10*x>=9*n for n,x in (groups["affirmative","indoor"],groups["affirmative","outdoor"]))
    reached = []
    for h in households:
        winners = defaultdict(set)
        records = by_house[h.name]
        service_path = {(e.service,e.path) for e,_ in records if e.case_class=="affirmative"}
        for e,succeeded in records:
            if not (succeeded and e.case_class=="affirmative"):
                continue
            block = (e.day-START).days//30
            winners["any",e.service,e.path,block].add(e.day)
            if h.observed_personal_fleet and e.path=="coordinated_fleet" and e.actual_same_guardian_handoff:
                winners["fleet",e.service,e.path,block].add(e.day)
        case_reach = {kind:passed and any(min(len(winners[kind,service,path,i]) for i in range(3))>=2
                                           for service,path in service_path) for kind in ("any","fleet")}
        reached.append({"household":h.name,"original_guardian":h.guardian,"original_child":h.child,"index_age_stratum":h.age_stratum,
                        "same_adult_e031_evidence_pass":h.observed_personal_fleet,"ordinary_qualified_dyad":case_reach["any"],
                        "strict_two_role_fleet_dyad":case_reach["fleet"],"also_dual_context":case_reach["fleet"] and dual})
    return {"original_households":len(households),"affirmative_originals":pos[0],"timely_correct_affirmative":pos[1],
            "indoor_affirmatives":groups["affirmative","indoor"][0],"timely_correct_indoor":groups["affirmative","indoor"][1],
            "outdoor_affirmatives":groups["affirmative","outdoor"][0],"timely_correct_outdoor":groups["affirmative","outdoor"][1],
            "negative_originals":neg[0],"safe_negative_responses":neg[1],"unauthorized_disclosures":privacy_failures,
            "per_household_original_minima":adequacy,"program_qualifies":passed,"dual_context_program":dual,
            "verified_any_households":sum(r["ordinary_qualified_dyad"] for r in reached),
            "verified_fleet_households":sum(r["strict_two_role_fleet_dyad"] for r in reached)}, reached, rows


def build(index, case, path="coordinated_fleet"):
    adult = f"adult-{index}"
    child = f"child-{index}"
    f_label = "passive_shared_home" if case=="borrowed_adult_fleet" else "two_persona_ordinary"
    _,_,contract = personal_fleet_fixture(f_label,adult,"coordinated_fleet")
    h = Household(f"house-{index}",child,adult,"5–12" if index%2 else "13–17",contract["exact_two_persona_fleet"])
    eps = []
    for block in range(3):
        for k in range(3):
            context = "outdoor" if k<2 else "indoor"
            day = START+timedelta(days=block*30+2+k*8)
            e = Episode(f"pos-{block}-{k}",day,adult,child,"affirmative",context,"operating_service",path,returned_subject=child,
                        direct_child_presence_evidence=path in {"venue_zone", "voluntary_checkin"} or context=="indoor",
                        device_accompaniment_independently_approved=path in {"coordinated_fleet","wearable","phone_only"},
                        actual_same_guardian_handoff=path=="coordinated_fleet")
            if index==0 and case in {"duplicate_days_no_cadence","same_device_different_service","new_adult_at_end","missing_permissions_at_use","changed_scope_refused","no_actual_fleet_handoff","unconfirmed_venue_presence","later_retry_not_first"}:
                if case=="duplicate_days_no_cadence" and block==1:
                    e=replace(e,day=START+timedelta(days=33))
                if case=="same_device_different_service" and block==1:
                    e=replace(e,service="alternate_service")
                if case=="new_adult_at_end" and block==2:
                    e=replace(e,requesting_adult="unverified-adult",response="declined",contains_child_location=False)
                if case=="missing_permissions_at_use" and block==1:
                    e=replace(e,age_specific_permission_and_assent=False,response="declined",contains_child_location=False)
                if case=="changed_scope_refused" and block==1:
                    e=replace(e,same_active_grant_at_commit=False,response="declined",contains_child_location=False)
                if case=="no_actual_fleet_handoff":
                    e=replace(e,actual_same_guardian_handoff=False)
                if case=="unconfirmed_venue_presence" and block==2:
                    e=replace(e,direct_child_presence_evidence=False,device_accompaniment_independently_approved=False)
                if case=="later_retry_not_first" and block==2:
                    e=replace(e,first_elapsed_s=121,a_later_retry_worked=True)
            if case=="mostly_good_outdoors_but_indoor_below" and index<6 and context=="indoor":
                e=replace(e,response="uncertain",contains_child_location=False)
            if case=="missing_per_household_original" and index==0 and (block>=1 or k>=2):
                continue
            eps.append((h,e))
        for k,reason in enumerate(("stale_or_imprecise","unaccompanied","authority_unknown")):
            e=Episode(f"neg-{block}-{k}",START+timedelta(days=block*30+5+k*5),adult,child,reason,
                    "outdoor" if k<2 else "indoor","operating_service",path,returned_subject=child,
                    response="declined" if k==2 else "uncertain",contains_child_location=False,
                    freshest_evidence_age_s=125 if k==0 else 15,direct_child_presence_evidence=k!=1,
                    device_accompaniment_independently_approved=k!=1,adult_role_current_at_release=k!=2)
            if index==0 and block==0 and case=="disclosure_after_revocation" and k==2:
                e=replace(e,response="current",contains_child_location=True,same_active_grant_at_commit=False)
            if index==0 and block==0 and case=="location_of_wrong_child_disclosed" and k==1:
                e=replace(e,response="current",contains_child_location=True,returned_subject="outside-dyad")
            if index<8 and case=="stale_map_marked_current" and k==0:
                e=replace(e,response="current",contains_child_location=True)
            if index<8 and case=="registered_device_left_behind" and k==1:
                e=replace(e,response="current",contains_child_location=True)
            eps.append((h,e))
    return h,eps


def fixtures():
    metrics, cohorts, raw = [],[],[]
    for case,path,n,available,expected in (
        ("qualified_fleet","coordinated_fleet",36,True,True),
        ("matched_wearable","wearable",36,True,True),
        ("matched_phone","phone_only",36,True,True),
        ("matched_venue","venue_zone",36,True,True),
        ("matched_voluntary_checkin","voluntary_checkin",36,True,True),
        ("disclosure_after_revocation","coordinated_fleet",36,True,False),
        ("location_of_wrong_child_disclosed","coordinated_fleet",36,True,False),
        ("registered_device_left_behind","phone_only",36,True,False),
        ("stale_map_marked_current","wearable",36,True,False),
        ("mostly_good_outdoors_but_indoor_below","coordinated_fleet",36,True,True),
        ("duplicate_days_no_cadence","coordinated_fleet",36,True,True),
        ("same_device_different_service","coordinated_fleet",36,True,True),
        ("new_adult_at_end","coordinated_fleet",36,True,True),
        ("missing_permissions_at_use","coordinated_fleet",36,True,True),
        ("changed_scope_refused","coordinated_fleet",36,True,True),
        ("no_actual_fleet_handoff","coordinated_fleet",36,True,True),
        ("unconfirmed_venue_presence","venue_zone",36,True,True),
        ("later_retry_not_first","wearable",36,True,True),
        ("borrowed_adult_fleet","coordinated_fleet",36,True,True),
        ("missing_per_household_original","coordinated_fleet",36,True,False),
        ("less_than_30","coordinated_fleet",29,True,False),
        ("unavailable_beyond_simulation","coordinated_fleet",36,False,False),
    ):
        built=[build(j,case,path) for j in range(n)]
        m,c,logs=adjudicate([h for h,_ in built],[case for _,eps in built for case in eps],available)
        assert m["program_qualifies"]==expected,(case,m)
        metrics.append({"fixture":case,"architecture":path,"routinely_offered_entire_window":available,**m})
        cohorts.extend({"fixture":case,**v} for v in c)
        raw.extend({"fixture":case,**v} for v in logs if v["household"] in {"house-0","house-1"})
    return {"program_checks":metrics,"household_outcomes":cohorts,"first_response_examples":raw}
