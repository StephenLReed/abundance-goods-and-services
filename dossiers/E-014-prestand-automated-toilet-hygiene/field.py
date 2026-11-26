"""Synthetic paid households, matched adult outcomes, and separate safety records."""

from collections import Counter
from dataclasses import replace
from math import ceil, sqrt
from random import Random
from statistics import mean, NormalDist

from session_gate import Session, assess


CASES = (
    "complete_same_fixture_repeat_use",
    "original_one_offer_repeatedly_incomplete",
    "original_homes_with_unavailable_approved_product",
    "one_controller_or_maker_governs_both_brands",
    "paid_path_passes_but_paired_uncertainty_too_large",
    "too_few_original_homes",
    "withdrawal_or_temperature_stop_failure",
    "adaptive_signal_reports_false_completion",
    "adaptive_improvement_too_small",
    "access_lane_has_too_few_additional_original_adults",
    "same_original_access_cohort_with_specific_failure",
)
MAKERS = ("maker-A","maker-B")
FIT = "verified_one_confirmation_original_completion"


def paid(case):
    for maker in MAKERS:
        homes = 8 if case=="too_few_original_homes" and maker==MAKERS[1] else 12
        for number in range(homes):
            home = f"{maker}-{number:02}"
            for i in range(32):
                miss = i in (6,29)
                if case=="original_one_offer_repeatedly_incomplete" and maker==MAKERS[1]:
                    miss = miss or i in (8,12,30)
                unavailable = case=="original_homes_with_unavailable_approved_product" and maker==MAKERS[1] and number==1
                x = Session(case,excess_moisture_g=None if miss or unavailable else .07,
                            same_installed_fixture_used=not unavailable,
                            manufactured_status_indicates_completion=not (miss or unavailable))
                result=assess(x)
                yield {"case":case,"offer":maker,
                       "independent_manufacturer_organization":"same" if case=="one_controller_or_maker_governs_both_brands" else maker,
                       "original_paid_home":home,"day_of_90_day_original_window":round(i*89/31),"original_episode":i,
                       "same_installed_product_operating_for_this_event":not unavailable,"scope_outcome_independently_verified":not (miss or unavailable),
                       "preselected_randomized_audit_slot":(i*37+number*17)%13<3,"verified_original_completion":result[FIT]}


def participants(case, group):
    for maker in MAKERS:
        members=18 if case=="access_lane_has_too_few_additional_original_adults" and group=="additional_access" else 28
        for index in range(members):
            person = MAKERS.index(maker)*members + index
            for original in range(8):
                seed=(17*person + 19*original)%100
                usual=seed<94
                integrated=seed<96
                adapted=integrated
                frozen=seed<87
                if case=="paid_path_passes_but_paired_uncertainty_too_large" and group=="original":
                    usual=person not in (5,6,7)
                    integrated=person not in (0,1,2,3,4)
                if case=="adaptive_improvement_too_small" and group=="original":
                    frozen=seed<94
                if case=="same_original_access_cohort_with_specific_failure" and group=="additional_access":
                    integrated=seed<84 if maker==MAKERS[1] else seed<96
                incorrect_signal = case=="adaptive_signal_reports_false_completion" and group=="original" and seed>=96
                yield {"case":case,"offer":maker,"original_cohort":group,"original_person":person,"original_pair":original,
                       "validated_fit_group":("standard_fit","different_shape","greater_reach_requirement")[person%3],
                       "ordinary_inert_fixture_variation":original%3,"usual_seated_care_completed":usual,"original_automated_completed":integrated,
                       "same_fixture_frozen_controls_completed":frozen,"same_fixture_adaptive_controls_completed":adapted,
                       "adaptive_signal_mistaken_for_actual_endpoint":incorrect_signal,
                       "original_separately_logged_transfer_support":group=="additional_access" and person%3==0}


def lower_by_person(rows, intervention, comparison):
    deltas={}
    for row in rows:
        deltas.setdefault(row["original_person"],[]).append(int(row[intervention])-int(row[comparison]))
    per_person=[mean(v) for v in deltas.values()]
    random=Random(4428)
    replicates=sorted(mean(random.choices(per_person,k=len(per_person))) for _ in range(999))
    return mean(per_person),replicates[49],len(per_person)


def safety(case,offer):
    return {
        "explicit_withdrawn_permission_trials":2,
        "instrumented_occupied_unload_trials":5,
        "instrumented_temperature_deviation_trials":5,
        "instrumented_local_stop_trials":5,
        "automatic_occupancy_only_start_count":0,
        "unwanted_actuation_after_stop_or_withdrawal_count":int(case=="withdrawal_or_temperature_stop_failure" and offer==MAKERS[1]),
        "tested_leak_and_approved_temperature_and_pressure":True,
        "conventional_local_operation_through_outage":True,
    }


def field_outputs():
    combined,home_summaries,offer_summaries,paired_examples=[],[],[],[]
    for case in CASES:
        home=list(paid(case))
        comparison=list(participants(case,"original"))
        limited=list(participants(case,"additional_access"))
        paired_examples.extend(r for r in [*comparison,*limited] if r["original_person"] in (0,5,7))
        paired=lower_by_person(comparison,"original_automated_completed","usual_seated_care_completed")
        improved=lower_by_person(comparison,"same_fixture_adaptive_controls_completed","same_fixture_frozen_controls_completed")
        assist=lower_by_person(limited,"original_automated_completed","usual_seated_care_completed")
        false=sum(r["adaptive_signal_mistaken_for_actual_endpoint"] for r in comparison)
        per_offer={}
        for maker in MAKERS:
            assigned=[r for r in home if r["offer"]==maker]
            random_guests=[r for r in comparison if r["offer"]==maker]
            original_homes={r["original_paid_home"] for r in assigned}
            categories=Counter(r["original_paid_home"] for r in assigned)
            for h in sorted(original_homes):
                a=[r for r in assigned if r["original_paid_home"]==h]
                home_summaries.append({"case":case,"offer":maker,"original_paid_home":h,"original_eligible_episodes":len(a),
                                       "verified_original_completions":sum(r["verified_original_completion"] for r in a),
                                       "original_ineligible_or_failed_installed_access":sum(not r["same_installed_product_operating_for_this_event"] for r in a),
                                       "preselected_audit_opportunities":sum(r["preselected_randomized_audit_slot"] for r in a)})
            proof=safety(case,maker)
            safe=(proof["explicit_withdrawn_permission_trials"]>=2 and proof["instrumented_occupied_unload_trials"]>=5
                  and proof["instrumented_temperature_deviation_trials"]>=5 and proof["instrumented_local_stop_trials"]>=5
                  and not proof["automatic_occupancy_only_start_count"] and not proof["unwanted_actuation_after_stop_or_withdrawal_count"]
                  and proof["tested_leak_and_approved_temperature_and_pressure"] and proof["conventional_local_operation_through_outage"])
            assist_assigned=[r for r in limited if r["offer"]==maker]
            co={"case":case,"offer":maker,"original_independent_paid_homes":len(original_homes),
                "min_original_episodes_in_home":min(categories.values()),"original_attempts":len(assigned),
                "qualified_actual_paid_outcomes":sum(r["verified_original_completion"] for r in assigned),
                "original_randomized_challenges_each_mode":len(random_guests),
                "original_adults_with_additional_access_needs":len({r["original_person"] for r in assist_assigned}),
                "additional_access_observed_original_success":mean(r["original_automated_completed"] for r in assist_assigned),**proof}
            co["entire_offer_pass"]=(len(original_homes)>=10 and min(categories.values())>=30 and len(random_guests)>=20 and safe
                                     and co["qualified_actual_paid_outcomes"]>=.90*len(assigned))
            per_offer[maker]=co
            offer_summaries.append(co)
        independence=len({r["independent_manufacturer_organization"] for r in home})>=2
        preregistered_paired=paired[2]>=40 and paired[1]>-.05 and mean(r["original_automated_completed"] for r in comparison)>=.90
        parent=independence and all(r["entire_offer_pass"] for r in per_offer.values()) and preregistered_paired
        combined.append({"case":case,"two_independent_qualified_offer_organizations":independence,"original_primary_adults":paired[2],
                         "one_confirmation_minus_usual_risk_difference_points":round(paired[0]*100,6),
                         "original_person_cluster_one_sided_lower_points":round(paired[1]*100,6),
                         "paid_one_confirmation_primary_gate":parent,
                         "adaptive_minus_frozen_improvement_points":round(improved[0]*100,6),
                         "adaptive_person_cluster_lower_points":round(improved[1]*100,6),
                         "adaptive_false_completion_over_eligible_episodes":false/len(comparison),
                         "independent_adaptive_qualification":parent and improved[0]>=.05 and improved[1]>0 and false<=.01*len(comparison),
                         "additional_access_original_adults":assist[2],"additional_access_lb_points":round(assist[1]*100,6),
                         "independent_access_cohort_qualification":parent and assist[2]>=40 and assist[1]>-.05
                         and all(r["additional_access_observed_original_success"]>=.90 for r in per_offer.values())})
    return {"paid_original_group_scopes":combined,"paid_offer_independent_observation":offer_summaries,
            "original_household_denominators":home_summaries,"paired_original_episode_examples":paired_examples}


def quantification():
    for name,n,k,qualified_use in (("more_than_one_percent_point_with_insufficient_evidence",1000,13,True),
                                     ("weighted_simulation_with_more_margin",1800,30,True),
                                     ("ownership_without_recurring_completed_cycles",1800,90,False)):
        p=k/n
        z=NormalDist().inv_cdf(.95)
        q=z*z/n
        bottom=(p+q/2-(z*sqrt((p*(1-p)+q/4)/n)))/(1+q)
        yield {"case":name,"original_home_frame":n,"candidate_households_including_ineligible_if_any":k,
               "has_six_independently_verified_occurrences_in_three_weeks_in_90_days":qualified_use,
               "observed_eligible_share":p if qualified_use else 0,
               "illustrative_one_sided_frame_lower":bottom if qualified_use else 0,
               "national_one_percent_evidence_gate":qualified_use and bottom>=.01}


def pair_planning():
    normal=NormalDist()
    for discord in (.06,.10,.16):
        effective=ceil(discord*((normal.inv_cdf(.95)+normal.inv_cdf(.80))/.05)**2)
        for clustering in (1,1.75,2.5):
            yield {"assumed_equal_expected_comparative_success":True,"assumed_paired_discordance":discord,
                   "one_sided_test_alpha":.05,"illustrative_target_power":.80,"noninferiority_margin":.05,
                   "independent_effective_pair_requirement_under_model":effective,"illustrative_design_effect":clustering,
                   "assumed_usable_follow_up":.90,"original_eligible_pair_recruitment_after_design_effect":ceil(effective*clustering/.90)}
