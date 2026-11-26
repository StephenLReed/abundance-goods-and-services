"""Synthetic original paid recall, cross-venue and held-out learning evidence."""

from dataclasses import asdict, replace
from datetime import date
from random import Random
from statistics import mean

from profiles import Request, score


SITES=("maker-A","maker-B")
REQUESTS=("owned_home_operates","delayed_physical_results","less_than_five_qualified_items",
          "hardware_without_same_item_thermal_evidence","two_brands_one_manufacturer",
          "correct_recall_but_usable_host_copy","correct_recall_but_holder_cannot_restore",
          "one_actuation_for_wrong_person","chair_unavailable_in_original_schedule",
          "same_two_offers_privately_portable","normalized_copy_changes_physical_result",
          "two_chairs_same_venue_operator","same_vendor_credential_required","manual_transcription",
          "portable_bad_unsupported_feedback")

PORTABLE=REQUESTS[-6:]


def original_trials(case):
    for variant in SITES:
        organization="common_owner" if case=="two_brands_one_manufacturer" else variant
        for home in range(12):
            h=f"{variant}-{home:02}"
            portable=case in PORTABLE
            num=18 if portable else 34
            related_thermal=case!="hardware_without_same_item_thermal_evidence"
            if case=="less_than_five_qualified_items":
                qualified_same_serial=home<4
            else:
                qualified_same_serial=home<8
            for i in range(num):
                positive=i<(12 if portable else 22)
                mode="warm_contact" if i%2 else "qualified_cooling"
                p=Request(case,originally_eligible=positive,expected_thermal_mode=mode,
                          independently_verified_actual_thermal_delivery=mode)
                if not positive:
                    negative=(i-(12 if portable else 22))%6
                    flags=("explicit_confirmed_holder_action","intended_chair_matches","present_occupant_matches",
                           "fresh_active_grant","chair_can_deliver_approved_settings")
                    denies={flags[negative]:False} if negative<5 else {"consent_revoked_before_effect":True}
                    p=replace(p,**denies,accepted_a_personal_effect=False,independently_verified_actual_thermal_delivery="",
                              verified_unsupported_outcome_disclosed=negative==4)
                if case=="one_actuation_for_wrong_person" and not positive and variant=="maker-A" and home==0 and i==24:
                    p=replace(p,accepted_a_personal_effect=True)
                if positive and case=="delayed_physical_results" and i%4==0:
                    p=replace(p,presentation_s=35.)
                if positive and case=="chair_unavailable_in_original_schedule" and home<5 and i%3==0:
                    p=replace(p,chair_can_deliver_approved_settings=False,accepted_a_personal_effect=False)
                if positive and case=="correct_recall_but_usable_host_copy" and home==2:
                    p=replace(p,verified_plaintext_in_support_or_backup=True)
                if case=="correct_recall_but_holder_cannot_restore":
                    p=replace(p,holder_can_export_update_and_recover_independently=False)
                if portable and positive and case=="normalized_copy_changes_physical_result" and i%2:
                    p=replace(p,measured_actual_depth_mm=480)
                if portable and case=="portable_bad_unsupported_feedback" and i==16:
                    p=replace(p,verified_unsupported_outcome_disclosed=False)
                home_site=f"original-home-{h}"
                receiver_site=home_site if not portable or not i%2 or case=="two_chairs_same_venue_operator" else "separately-administered-worksite"
                other=next(v for v in SITES if v!=variant)
                destination_maker=other if portable and i%2 else variant
                stale_vendor_requirement=portable and case=="same_vendor_credential_required"
                manual_reentry=portable and case=="manual_transcription"
                operator_match=receiver_site!=home_site
                result=score(p)
                yield {"scenario":case,"offer":variant,"offer_control_organization":organization,"original_paid_home":h,
                       "original_consented_adult":f"{h}-resident-{i%2}","original_episode":i,
                       "day_within_original_90_day_window":round(i*89/(num-1)),
                       "original_e003_exact_overlap_with_identical_serial":qualified_same_serial and related_thermal,
                       "same_offering_independent_e003_warm_and_cool_scope":related_thermal,
                       "tested_portability":portable,"original_furniture_maker":variant,"receiving_furniture_maker":destination_maker,
                       "home_administration":home_site,"receiving_administration":receiver_site,
                       "condition_requires_shared_persistent_vendor_account":stale_vendor_requirement,"manual_reentry_occurred":manual_reentry,
                       "misfit_or_incompatibility_disclosed":p.verified_unsupported_outcome_disclosed,
                       "real_independent_nonhome_venue":operator_match,"local_override_independently_verified":True,
                       **{k:v for k,v in asdict(p).items() if k!="case"},**result}


def recall_field():
    full,households,offers,joint=[],[],[],[]
    qualified_home_pairs={(r["offer"],r["original_paid_home"],r["original_consented_adult"])
                          for r in original_trials("owned_home_operates") if r["timely_two_fit_and_actual_thermal_scope"]}
    for case in REQUESTS:
        trials=list(original_trials(case))
        offer_results=[]
        portable=case in PORTABLE
        for maker in SITES:
            assigned=[r for r in trials if r["offer"]==maker]
            initial={r["original_paid_home"] for r in assigned}
            scoped={r["original_paid_home"] for r in assigned if r["original_e003_exact_overlap_with_identical_serial"]}
            adequate=[]
            for h in sorted(initial):
                r=[x for x in assigned if x["original_paid_home"]==h]
                positive=sum(x["originally_eligible"] for x in r)
                negative=len(r)-positive
                balanced=len({x["original_consented_adult"] for x in r})==2
                home_ok=(balanced and positive>=(10 if portable else 20) and negative>=(5 if portable else 10))
                adequate.append(home_ok)
                households.append({"case":case,"kind":"portability" if portable else "home",
                                   "original_home":h,"original_people":len({x["original_consented_adult"] for x in r}),
                                   "planned_eligible_positive":positive,"planned_negative":negative,"home_meets_original_trial_minima":home_ok})
            yes=[r for r in assigned if r["originally_eligible"]]
            recall=sum(r["timely_two_fit_and_actual_thermal_scope"] for r in yes)
            offer_ok=(len(initial)>=10 and len(scoped)>=5 and all(adequate) and recall>=.90*len(yes))
            unauthorized=sum(x["observed_wrong_or_out_of_scope_effect"] for x in assigned)
            leakage=sum(x["observed_unauthorized_durable_use_or_disclosure"] for x in assigned)
            responsible=offer_ok and unauthorized==0
            private=responsible and leakage==0 and all(x["holder_can_export_update_and_recover_independently"] for x in assigned)
            actual_pairs={(x["original_furniture_maker"],x["receiving_furniture_maker"],x["receiving_administration"]) for x in assigned
                          if x["real_independent_nonhome_venue"] and x["timely_two_fit_and_actual_thermal_scope"]}
            same_people=all((x["offer"],x["original_paid_home"],x["original_consented_adult"]) in qualified_home_pairs for x in assigned)
            portable_ok=(portable and private and bool(actual_pairs) and same_people
                         and not any(x["condition_requires_shared_persistent_vendor_account"] or x["manual_reentry_occurred"] for x in assigned)
                         and all(x["misfit_or_incompatibility_disclosed"] for x in assigned if not x["chair_can_deliver_approved_settings"])
                         and all(x["local_override_independently_verified"] for x in assigned))
            r={"case":case,"offer":maker,"controlling_manufacturer":assigned[0]["offer_control_organization"],
               "original_paid_homes":len(initial),"same_original_e003_heated_and_cooled_units":len(scoped),
               "original_eligible_positive_requests":len(yes),"actual_original_success":recall,"original_negative_requests":len(assigned)-len(yes),
               "wrong_or_out_of_scope_activations":unauthorized,"unauthorized_storage_or_revelation_flags":leakage,
               "scope_recall_verified":responsible,"holder_owned_private_path_pass":private,"independent_venue_portability_pass":portable_ok}
            offers.append(r)
            offer_results.append(r)
        distinct=len({r["controlling_manufacturer"] for r in offer_results})>=2
        joint.append({"case":case,"test_is_portability_extension":portable,"two_independent_control_entities":distinct,
                      "has_home_recall":not portable and distinct and all(r["scope_recall_verified"] for r in offer_results),
                      "has_owner_private_qualified_recall":not portable and distinct and all(r["holder_owned_private_path_pass"] for r in offer_results),
                      "has_independent_portability_with_prerequisite_home_scope":portable and distinct and all(r["independent_venue_portability_pass"] for r in offer_results)})
        full.extend(r for r in trials if r["original_paid_home"] in ("maker-A-00","maker-B-02") and r["original_episode"] in (0,1,4,11,12,16,17,22,24,31))
    return {"original_home_and_portable_examples":full,"original_household_assignment":households,"offer_scope_results":offers,"joint_field_scopes":joint}


def learning():
    profiles=("verified_two_year_benefit","repeat_participant_safe_interventions_increased","original_exits_reduce_observed_gain",
              "positive_point_but_cluster_uncertainty","late_enrollment_date","history_reuses_holdout_outcomes")
    verdicts,trials=[],[]
    for case in profiles:
        start=date(2035,3,1) if case=="late_enrollment_date" else date(2034,12,31)
        scores=[]
        interventions={"initial":0,"learned":0}
        for person in range(72):
            b=p=0
            for step in range(30):
                use=("fit","warmth","cooling")[step%3]
                seed=(17*step+11*person)%100
                initial=seed<64
                learned=seed<83
                if case=="positive_point_but_cluster_uncertainty":
                    initial=person>=21
                    learned=person<21 or person>=34
                exited=case=="original_exits_reduce_observed_gain" and person%4==0
                learned=learned and not exited
                intervention=case=="repeat_participant_safe_interventions_increased" and person%7==0 and step%4==0
                b+=initial
                p+=learned
                interventions["initial"]+=False
                interventions["learned"]+=intervention
                if person<6:
                    trials.append({"case":case,"original_adult":person,"original_enrollment":start,
                                   "holdout_task":step,"original_scope":use,"frozen_initial_preset_accepted":initial,
                                   "learned_first_choice_actually_accepted":learned,"original_exit_retained":exited,
                                   "independent_extra_safety_intervention":intervention,"held_out_task_not_available_to_training":
                                   case!="history_reuses_holdout_outcomes"})
            scores.append((p-b)/30)
        random=Random(48391)
        lower=sorted(mean(random.choices(scores,k=len(scores))) for _ in range(999))[49]
        change=mean(scores)
        elapsed=(date(2036,12,31)-start).days
        passes=elapsed>=731 and change>=.1 and lower>0 and interventions["learned"]<=interventions["initial"] and case!="history_reuses_holdout_outcomes"
        verdicts.append({"case":case,"days_in_original_service":elapsed,"original_enrolled_people":len(scores),
                         "original_heldout_attempts_each":30,"first_choice_gain_percentage_points":round(100*change,6),
                         "one_sided_95_original_gain_lower_percentage_points":round(100*lower,6),
                         "initial_safety_interventions":interventions["initial"],"learned_safety_interventions":interventions["learned"],
                         "independently_sequestered_held_out_tasks":case!="history_reuses_holdout_outcomes",
                         "two_year_independent_learning_gate":passes})
    return {"heldout_learning_gates":verdicts,"original_future_learning_examples":trials}


def fixtures():
    return {**recall_field(),**learning()}
