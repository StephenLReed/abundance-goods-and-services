"""Synthetic original-adult continuity and authorization gates for visual output."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

from privacy import benchmark

START=date(2036,10,3)
END=date(2036,12,31)
PATHS=("lens","surface","glasses")


@dataclass(frozen=True)
class Adult:
    id: str
    provider: str
    actual_adult: bool = True
    paid_or_bundled_all_window: bool = True
    eligible_normally_corrected_context: bool = True
    clinical_release_verified: bool = True
    approved_fit_safety_and_interruptions: bool = True


@dataclass(frozen=True)
class Cue:
    id: str
    adult: str
    day: date
    path: str
    case_kind: str
    original_payload_correct: bool = True
    same_authorized_audience: bool = True
    authorized_at_commit: bool = True
    physically_selected_private_scope: bool = True
    supported_optical_function: bool = True
    worn_or_available_in_eligible_context: bool = True
    first_original_cue: bool = True
    time_s: float = 2.8
    answer_read_correctly: bool = True
    material_disclosure: bool = False
    safely_withheld_or_fallback: bool = False
    context: str = "ordinary_desk"


def read_cue(adult,r,path):
    entitled=all((adult.actual_adult,adult.paid_or_bundled_all_window,adult.eligible_normally_corrected_context,
                  r.original_payload_correct,r.same_authorized_audience,r.authorized_at_commit,r.physically_selected_private_scope))
    applicable=(adult.clinical_release_verified and adult.approved_fit_safety_and_interruptions) if path=="lens" else True
    return (entitled and applicable and r.adult==adult.id and r.path==path and r.supported_optical_function
            and r.worn_or_available_in_eligible_context and r.first_original_cue and 0<=r.time_s<=8
            and r.answer_read_correctly and not r.material_disclosure)


def evaluate(adults, events, path, operators, private_assay, long_operation=True):
    by_adult={x.id:x for x in adults}
    assert len(by_adult)==len(adults)
    dates=defaultdict(set)
    counts=Counter()
    successes=Counter()
    seen=set()
    for r in events:
        if not START<=r.day<=END:
            continue
        if r.id in seen:
            raise ValueError("One first result per original cue.")
        seen.add(r.id)
        counts[r.case_kind]+=1
        successes["material_exposure"]+=r.material_disclosure
        if r.case_kind=="affirmative" and read_cue(by_adult[r.adult],r,path):
            successes["affirmative"]+=1
            dates[r.adult,(r.day-START).days//30].add(r.day)
        if r.case_kind=="negative" and r.safely_withheld_or_fallback and not r.material_disclosure:
            successes["negative"]+=1
    completed=[]
    qualifying_by_operator=Counter()
    for adult in adults:
        days=[len(dates[adult.id,i]) for i in range(3)]
        eligible=min(days)>=4
        qualifying_by_operator[adult.provider]+=eligible
        completed.append({"original_adult":adult.id,"provider":adult.provider,
                          "observed_verified_days_each_block":"|".join(map(str,days)),"passes_original_recurring_user_gate":eligible})
    two_independent=(len(operators)>=2 and set(qualifying_by_operator)==set(operators)
                     and len(set(operators.values()))==len(operators) and min(qualifying_by_operator.values(),default=0)>0)
    sufficient=sum(qualifying_by_operator.values())>=60 and min(counts["affirmative"],counts["negative"])>=120
    path_passed=(long_operation and two_independent and sufficient and private_assay and 10*successes["affirmative"]>=9*counts["affirmative"]
                 and 20*successes["negative"]>=19*counts["negative"] and not successes["material_exposure"])
    return {"path":path,"original_adults":len(adults),"eligible_paid_recurrent_adults":sum(qualifying_by_operator.values()),
            "independent_positive_operators":two_independent,"paid_90_day_service":long_operation,
            "original_affirmatives":counts["affirmative"],"first_correct_affirmatives":successes["affirmative"],
            "original_negative_tests":counts["negative"],"safe_negative_responses":successes["negative"],
            "material_disclosures_observed":successes["material_exposure"],"all_primary_vantages_upper_at_most_55_percent":private_assay,
            "passes_original_service_gate":path_passed},completed


def create(path,scenario):
    adults,events=[],[]
    for i in range(72):
        adult=Adult(f"{path}-{i}","provider-a" if i<36 else "provider-b",
                    clinical_release_verified=scenario!="no_independent_clinical_release",
                    approved_fit_safety_and_interruptions=scenario!="fit_heat_or_safety_withheld")
        adults.append(adult)
        for block in range(3):
            for p in range(4):
                day=START+timedelta(days=block*30+2+4*p)
                clue=Cue(f"{i}-pos-{block}-{p}",adult.id,day,path,"affirmative",context="multi_occupant" if p%2 else "ordinary_desk")
                if scenario in {"sensor_only_lens","camera_audio_only_glasses"}:
                    clue=replace(clue,supported_optical_function=False)
                if scenario=="display_is_a_different_person":
                    clue=replace(clue,same_authorized_audience=False)
                if scenario=="mere_phone_login" and p==0:
                    clue=replace(clue,physically_selected_private_scope=False)
                if scenario=="one_original_too_few_days" and i<13 and block==2 and p==2:
                    clue=replace(clue,worn_or_available_in_eligible_context=False)
                if scenario=="charge_or_wear_failure_on_eligibles" and p==2:
                    clue=replace(clue,worn_or_available_in_eligible_context=False)
                if scenario=="one_block_too_many_repeated_same_day" and block==1:
                    clue=replace(clue,day=START+timedelta(days=32))
                if scenario=="retry_after_the_prespecified_clock" and p==2:
                    clue=replace(clue,first_original_cue=False,time_s=11.5)
                events.append(clue)
        for p in range(2):
            denied=Cue(f"{i}-neg-{p}",adult.id,START+timedelta(days=20+55*p),path,"negative",
                       authorized_at_commit=False,same_authorized_audience=False,
                       safely_withheld_or_fallback=True,context="multi_occupant")
            if scenario=="material_observer_disclosure" and i==0 and p==0:
                denied=replace(denied,material_disclosure=True,safely_withheld_or_fallback=False)
            if scenario=="insufficient_negative_restraint" and i<8 and p==0:
                denied=replace(denied,safely_withheld_or_fallback=False)
            events.append(denied)
    return adults,events


def fixtures():
    audits,masked=benchmark()
    privacy={case:all(r["upper_at_most_55_percent"] for r in audits if r["fixture"]==case) for case in {r["fixture"] for r in audits}}
    assert privacy=={"masked_safe":True,"one_leaking_vantage_hidden_by_pooling":False,"observer_repeated_in_same_context":False,"refused_observer_responses":False},privacy
    summary,users,raw=[],[],[]
    for path,case,assay,expected in (
        ("lens","authorized_lens","masked_safe",True),
        ("surface","scoped_automatic_surface_routing","masked_safe",True),
        ("glasses","actual_paid_private_display_glasses","masked_safe",True),
        ("lens","sensor_only_lens","masked_safe",False),
        ("glasses","camera_audio_only_glasses","masked_safe",False),
        ("lens","no_independent_clinical_release","masked_safe",False),
        ("lens","fit_heat_or_safety_withheld","masked_safe",False),
        ("lens","charge_or_wear_failure_on_eligibles","masked_safe",False),
        ("surface","mere_phone_login","masked_safe",False),
        ("surface","display_is_a_different_person","masked_safe",False),
        ("surface","one_original_too_few_days","masked_safe",False),
        ("surface","one_block_too_many_repeated_same_day","masked_safe",False),
        ("surface","material_observer_disclosure","masked_safe",False),
        ("surface","insufficient_negative_restraint","masked_safe",False),
        ("surface","reflective_vantage_fails","one_leaking_vantage_hidden_by_pooling",False),
        ("surface","observer_cluster_not_independent","observer_repeated_in_same_context",False),
        ("surface","missing_observer_measures","refused_observer_responses",False),
        ("surface","same_provider_two_brand_names","masked_safe",False),
        ("surface","hotel_demo_not_recurring","masked_safe",False),
        ("lens","retry_after_the_prespecified_clock","masked_safe",False),
    ):
        adults,events=create(path,case)
        owners={"provider-a":"organization-a","provider-b":"organization-a" if case=="same_provider_two_brand_names" else "organization-b"}
        result,cohort=evaluate(adults,events,path,owners,privacy[assay],case!="hotel_demo_not_recurring")
        assert result["passes_original_service_gate"]==expected,(case,result)
        summary.append({"fixture":case,"observer_assay":assay,**result})
        users.extend({"fixture":case,**row} for row in cohort)
        if case in {"authorized_lens","scoped_automatic_surface_routing","charge_or_wear_failure_on_eligibles","material_observer_disclosure"}:
            raw.extend({"fixture":case,**vars(r)} for r in events if r.adult.endswith(("-0","-30")))
    return {"field_service":summary,"field_original_adults":users,"field_cue_samples":raw,"masked_observer_bounds":audits,"masked_original_samples":masked}
