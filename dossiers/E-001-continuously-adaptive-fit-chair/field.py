"""Synthetic paired fit, paid original household and qualification records."""

from random import Random
from statistics import mean

from bench import PATTERNS, ZONES


COMFORT_CASES=(
    ("active_vs_locked_pass",.72,.26,.88,0.),
    ("baseline_floor_too_low",.19,.31,.90,0.),
    ("only_comfort_improves",.76,.08,.92,0.),
    ("only_support_improves",.71,.28,.27,0.),
    ("wide_validation_interval",.78,.164,.53,.26),
    ("missing_bad_occupied_intervals",.74,.28,.93,0.),
    ("active_vs_common_reference",.83,.28,.93,0.),
    ("passive_vs_common_reference",.83,.24,.77,0.),
    ("powered_set_lock_vs_common_reference",.83,.22,.68,0.),
)


def paired_originals(case,base,improvement,comfort,variability):
    random=Random(16738)
    for person in range(72):
        size=("small","mid","large")[person%3]
        support="declared_mobility_need" if person%6<2 else "ordinary_supported_scope"
        # Shared draw for each original person across all of their paired activities.
        difference=improvement+random.uniform(-1,1)*variability
        gain=comfort+random.uniform(-1,1)*variability*3
        for task_index,task in enumerate(PATTERNS):
            active_first=bool(random.getrandbits(1))
            reference_rating=round(random.uniform(5.6,7.7),4)
            active_rating=round(max(1,min(10,reference_rating+gain+random.uniform(-.26,.23))),4)
            missing=case=="missing_bad_occupied_intervals" and (person%6==0 or task_index==2 and person%7==1)
            for zone,tolerance in zip(ZONES,(5.,5.,4.)):
                for interval in range(4):
                    lower=round(11+3*(person%3)+2*task_index+random.random(),4)
                    upper=lower+tolerance*.6
                    reference_error=max(0.,base+random.uniform(-.37,.40))
                    adapt_error=max(0.,reference_error*(1-difference)+random.uniform(-.045,.045))
                    reference_value=upper+tolerance*reference_error
                    active_value=upper+tolerance*adapt_error if not missing else None
                    yield {"case":case,"original_person":person,"registered_body_size":size,"registered_support_scope":support,
                           "original_activity":task,"independent_zone":zone,"occupied_interval":interval,"assigned_duration_minutes":3,
                           "candidate_mode_first_randomized":active_first,"prespecified_tolerance":tolerance,"matched_target_lower":lower,
                           "matched_target_upper":round(upper,4),"actual_reference_value":round(reference_value,5),
                           "actual_candidate_value":round(active_value,5) if active_value is not None else "",
                           "measured_reference_error":round(reference_error,6),"measured_candidate_error":round(adapt_error,6) if not missing else "",
                           "candidate_error_for_original_scope":round(adapt_error,6) if not missing else 2.,
                           "reference_comfort_rating":reference_rating,"actual_candidate_comfort_rating":active_rating if not missing else "",
                           "candidate_comfort_for_original_scope":active_rating if not missing else 1,
                           "original_candidate_observed":not missing}


def est(rows):
    original_error=mean(x[0] for x in rows)
    use_error=mean(x[1] for x in rows)
    return original_error,(original_error-use_error)/original_error,mean(x[2] for x in rows)


def comfort_results():
    groups,complete,examples=[],[],[]
    for case,base,improvement,comfort,variable in COMFORT_CASES:
        originals=list(paired_originals(case,base,improvement,comfort,variable))
        people=[]
        for i in range(72):
            t=[r for r in originals if r["original_person"]==i]
            choices=[r for r in t if r["independent_zone"]=="seat" and r["occupied_interval"]==0]
            people.append((mean(r["measured_reference_error"] for r in t),mean(r["candidate_error_for_original_scope"] for r in t),
                           mean(r["candidate_comfort_for_original_scope"]-r["reference_comfort_rating"] for r in choices)))
            if i<8:
                examples.extend(t)
        center=est(people)
        random=Random(43267)
        draws=[est(random.choices(people,k=len(people))) for _ in range(999)]
        lower=[sorted(r[i] for r in draws)[49] for i in (1,2)]
        relative_evaluable=center[0]>=.25
        ok=relative_evaluable and lower[0]>=.15 and lower[1]>=.5
        groups.append({"case":case,"original_people":len(people),"original_tasks_per_person":len(PATTERNS),
                       "baseline_normalized_mean_support_error":round(center[0],7),
                       "proportional_improvement_is_evaluable":relative_evaluable,"observed_proportional_improvement":round(center[1],7) if relative_evaluable else "",
                       "one_sided_95_proportional_improvement_lower":round(lower[0],7) if relative_evaluable else "",
                       "absolute_mean_normalized_support_improvement":round(center[0]-mean(r[1] for r in people),7),
                       "satisfaction_mean_gain_of_original_assigned_tasks":round(center[2],7),
                       "satisfaction_one_sided_95_lower":round(lower[1],7),
                       "risk_adjusted_fit_and_comfort_gate_passed":ok})
        demographics=(
            ("registered_support_scope",("ordinary_supported_scope","declared_mobility_need")),
            ("registered_body_size",("small","mid","large")),
        )
        for characteristic,groups_to_evaluate in demographics:
            for group in groups_to_evaluate:
                for activity in PATTERNS:
                    region=[r for r in originals if r[characteristic]==group and r["original_activity"]==activity]
                    seen=sum(r["original_candidate_observed"] for r in region)
                    complete.append({"case":case,"characteristic":characteristic,"supported_enrollment_group":group,
                                     "original_activity":activity,"assigned_occupied_intervals_across_zones":len(region),
                                     "verified_intervals_across_zones":seen,
                                     "observed_difference_of_means":round(mean(r["measured_reference_error"]-r["candidate_error_for_original_scope"] for r in region),7),
                                     "original_sample_missing_not_removed":len(region)-seen})
    return {"comfort_gates":groups,"comfort_group_diagnostics":complete,"comfort_original_examples":examples}


PAID_CASES=("two_qualified_independent_offers","shared_controlling_manufacturer","seller_demonstrations",
            "roster_restarted_after_return","network_loss_offline_unavailable","original_controller_not_witnessed",
            "programmed_adjustment_in_stable_period","one_offer_fails_scope","optional_repaired_originals_observed")


def paid_originals(case):
    for offer in ("A","B"):
        owner=f"holding-{offer}" if case!="shared_controlling_manufacturer" else "same-holding"
        for home in range(12):
            home_id=f"{offer}-{home:02}"
            original_asset=f"serial-{home_id}"
            for item in range(36):
                needed=item%3==0
                adapted=needed
                support=online=observed=True
                episode_has_spurious=False
                current_asset=original_asset
                complete_period=True
                independently_paid=not(case=="seller_demonstrations" and offer=="B" and home>=6)
                lower_gates=case!="one_offer_fails_scope" or offer=="A"
                maintained=True
                if case=="programmed_adjustment_in_stable_period" and offer=="B" and not needed and item%5==0:
                    episode_has_spurious=True
                if case=="roster_restarted_after_return" and offer=="A" and home<3 and item>=15:
                    current_asset=original_asset+"-new"
                    complete_period=False
                    maintained=False
                    support=online=False
                    adapted=False
                if case=="network_loss_offline_unavailable" and item%5==2:
                    online=support=False
                    adapted=False
                if case=="original_controller_not_witnessed" and offer=="B" and item in (2,11,23,27):
                    online=observed=False
                    adapted=False
                if case=="optional_repaired_originals_observed" and offer=="B" and home<4 and item==17:
                    online=False
                yield {"case":case,"offer":offer,"controlling_manufacturer":owner,"original_home":home_id,"original_asset":original_asset,
                       "observed_asset":current_asset,"original_period":item,"day_in_fixed_90_days":round(item*89/35),"needed_measured_adaptation":needed,
                       "actual_original_response_within_scope_and_time":observed and adapted,
                       "observed_spurious_motion_in_stable_or_other_interval":episode_has_spurious,
                       "whole_occupied_period_controller_and_support_verified":support and online and observed and complete_period,
                       "original_asset_period_not_restarted":complete_period,"asset_still_in_ordinary_use_at_end":maintained,
                       "independent_actual_paid_home":independently_paid,"same_model_and_offer_keeps_lower_qualification":lower_gates}


def paid_results():
    summary,offers,examples=[],[],[]
    for case in PAID_CASES:
        originals=list(paid_originals(case))
        checked=[]
        for offer in ("A","B"):
            assigned=[r for r in originals if r["offer"]==offer]
            homes={r["original_home"] for r in assigned}
            paid={r["original_home"] for r in assigned if r["independent_actual_paid_home"]}
            complete={home for home in paid if all(r["original_asset_period_not_restarted"] and r["asset_still_in_ordinary_use_at_end"]
                                                  for r in assigned if r["original_home"]==home)}
            initial_roster_ok=all(
                sum(r["original_home"]==h for r in assigned)>=30
                and sum(r["original_home"]==h and r["needed_measured_adaptation"] for r in assigned)>=10 for h in homes)
            needs=[r for r in assigned if r["needed_measured_adaptation"]]
            hits=sum(r["actual_original_response_within_scope_and_time"] for r in needs)
            supported=sum(r["whole_occupied_period_controller_and_support_verified"] for r in assigned)
            spurious=sum(r["observed_spurious_motion_in_stable_or_other_interval"] for r in assigned)
            valid=(len(paid)>=10 and len(complete)>=10 and initial_roster_ok and hits>=.90*len(needs)
                   and supported>=.95*len(assigned) and spurious==0
                   and all(r["same_model_and_offer_keeps_lower_qualification"] for r in assigned))
            result={"case":case,"offer":offer,"controlling_manufacturer":assigned[0]["controlling_manufacturer"],
                    "original_roster_homes":len(homes),"independent_unrelated_paid_homes":len(paid),
                    "original_paid_homes_operating_at_end":len(complete),"original_occupied_periods":len(assigned),
                    "required_adaptive_perturbations":len(needs),"correct_timed_adaptive_outcomes":hits,
                    "whole_original_periods_supported":supported,"spurious_stable_motion":spurious,"each_home_reaches_original_minima":initial_roster_ok,
                    "offer_passes":valid}
            offers.append(result)
            checked.append(result)
        controllers=len({r["controlling_manufacturer"] for r in checked})
        summary.append({"case":case,"separate_controlling_manufacturers":controllers,
                        "independent_qualified_paid_operation":controllers>=2 and all(r["offer_passes"] for r in checked)})
        examples.extend(r for r in originals if r["original_home"] in ("A-00","B-11") and r["original_period"] in (0,2,7,11,15,17,23,24,27,30,35))
    return {"paid_offer_gates":offers,"paid_joint_gates":summary,"paid_original_examples":examples}


def durability_results():
    cases=("all_original_units_quiet_and_durable","loud_under_ambient_limit","background_too_loud_to_assess",
           "one_unit_replaced_safety_component","one_unit_cycles_short","one_unit_performance_drift","one_safety_critical_event")
    observations,checks=[],[]
    for case in cases:
        all_ok=True
        for model in ("A","B"):
            for unit in range(3):
                cycles=100000
                noise=42+unit*.6
                ambient=33
                critical_replacement=critical_event=False
                max_drift=.044+unit*.012
                if model=="A" and unit==2:
                    if case=="loud_under_ambient_limit":
                        noise=46
                    if case=="background_too_loud_to_assess":
                        ambient=37
                    if case=="one_unit_replaced_safety_component":
                        critical_replacement=True
                    if case=="one_unit_cycles_short":
                        cycles=99700
                    if case=="one_unit_performance_drift":
                        max_drift=.118
                    if case=="one_safety_critical_event":
                        critical_event=True
                passed=(cycles>=100000 and ambient<=35 and noise<=45 and max_drift<=.10
                        and not critical_replacement and not critical_event)
                all_ok=all_ok and passed
                observations.append({"case":case,"model":model,"original_unit":unit+1,"loaded_representative_cycles":cycles,
                                     "background_dba":ambient,"maximum_adjusting_lamax_dba_at_one_meter":noise,
                                     "max_relative_range_stiffness_or_duty_drift":max_drift,"safety_critical_part_replaced":critical_replacement,
                                     "observed_safety_critical_event":critical_event,"original_unit_passed":passed})
        checks.append({"case":case,"required_original_units_per_model":3,"qualified_offers_tested":2,
                       "quiet_and_high_duty_extension_pass":all_ok})
    return {"quiet_original_units":observations,"quiet_and_durability_gates":checks}


def fixtures():
    return {**comfort_results(),**paid_results(),**durability_results()}
