"""Model original film-by-region removal, recovery, cared-for skin and paired modes."""

from collections import Counter, defaultdict
from math import sqrt
from random import Random
from statistics import median


SITES = ("complexion","contour","left_brow","right_brow","left_eye","right_eye","lips")
RESISTANT = ("water_resistant_face","water_resistant_exterior_lip","left_lashes","right_lashes")
WEAR = ("light_recent","dark_recent","light_aged","dark_aged","warm_mixed","cool_mixed")
ASSIGNMENTS = tuple(range(6))*3+(0,1)
DAYS = (2,6,10,14,18,22,28,33,37,41,45,49,54,59,62,66,71,76,82,88)


def scenarios():
    compact = {"form":"compact","phases":(5,20,9,7.2,3.1)}
    yield "paid_manual",{"form":"manual","phases":(6.1,31.8,6.1,9.6,3.3)}
    yield "paid_fitted",{"form":"fitted","phases":(8,22.5,8.2,8.1,4.1)}
    yield "noncontact_partial",{"form":"compact","phases":(1.67,7.2,2.2,0,.75),"partial":True,"care_unverified":True}
    yield "noncontact_full",compact
    yield "noncontact_full_retains_moisture",{**compact,"phases":(5,20,9,0,3.1)}
    yield "noncontact_removal_only",{**compact,"phases":(5,20,9,0,3.1),"care_unverified":True}
    yield "noncontact_five_seconds",{**compact,"phases":(.62,2.13,.82,.69,.40)}
    yield "five_seconds_misses_when_care_included",{**compact,"phases":(.62,2.13,.82,1.65,.40)}
    yield "resistant_and_mascara",{**compact,"phases":(5,28,8.1,8.4,4.7),"resistant":True}
    yield "mascara_original_boundary_failed",{**compact,"phases":(5,28,8.1,8.4,4.7),"resistant":True,"resistant_bad":True}
    yield "water_resistance_without_mascara_proof",{**compact,"resistant":True,"missing_lashes":True}
    yield "all_three_same_profile_window",{**compact,"joint":"all"}
    yield "matched_apply_remove_only",{**compact,"joint":"two"}
    yield "modes_national_only",{**compact,"joint":"different_home"}
    yield "resident_profile_mismatch",{**compact,"joint":"different_resident"}
    yield "device_mismatch",{**compact,"joint":"different_device"}
    yield "windows_do_not_match",{**compact,"joint":"different_window"}
    yield "modes_share_one_record",{**compact,"joint":"same_episode"}
    yield "lost_third_mode_duty",{**compact,"joint":"short_change"}
    yield "venue_only_manual",{"form":"manual","phases":(6.1,31.8,6.1,9.6,3.3),"venue":True}
    yield "manual_over_sixty",{"form":"manual","phases":(8.1,42,10,16.1,4.7)}
    for name,patch in {
        "right_eye_bound_below_95":{"bad_region":True},
        "apparently_clean_but_marker_remains":{"residue":True},
        "low_initial_marker_unknown":{"weak_initial":True},
        "assay_resolution_worse_than_two_percent":{"assay_loq":True},
        "agent_quenches_signal":{"quench":True},
        "old_edge_visible_on_bare_reference":{"edge":True},
        "capture_bound_below_95_balance_passes":{"weak_capture":True},
        "balance_missing_mass":{"missing_capture":True},
        "eye_transfer_balance_passes":{"transfer":True},
        "blocked_detection_in_motion":{"blind_fault":True},
        "failure_to_stop":{"failed_stop":True},
        "hydration_ci_crosses_margin":{"wide_hydration":True},
        "discomfort":{"discomfort":True},
        "paired_acceptability_misses_bound":{"acceptability_low":True},
        "new_irritation":{"irritation":True},
        "pooled_residue_at_15_minutes":{"puddle":True},
        "application_external_to_same_device":{"outside_care":True},
        "missing_fifteen_minute_followup":{"missing_followup":True},
        "precleaned_start":{"precleaned":True},
        "misses_independent_direct_record":{"missing_direct":True},
        "omits_original_wear_class":{"wear_class_shortfall":True},
        "eligible_abort_wrongly_omitted":{"excess_aborts":True},
        "shared_operating_company":{"shared_owner":True},
        "second_offer_unpaid":{"unpaid":True},
        "compact_frame_required":{"braced":True},
        "repositioning_requires_second_command":{"reposition":True},
        "too_heavy_after_collection":{"heavy":True},
        "gap_too_small":{"out_of_range":True},
        "unrecorded_hand_finishing":{"manual_finish":True},
    }.items():
        yield name,{**compact,**patch}


def lower(mean,sd,n,deff):
    return mean-1.70*sd*sqrt(deff/n)


def scope_sites(plan):
    if plan.get("partial"):
        return ("complexion",)
    extras = RESISTANT[:2] if plan.get("missing_lashes") else RESISTANT
    return SITES+extras if plan.get("resistant") else SITES


def markers(label,plan,supplier):
    for j,condition in enumerate(WEAR):
        for k,site in enumerate(scope_sites(plan)):
            for lab,n,deff in (("bench",64,1.05),("screened_human",84,1.24)):
                human = lab=="screened_human"
                point = 97.92-(k%4)*.12-(j%3)*.075-(.13 if human else 0)
                sd = 2.45+(k%3)*.22
                if plan.get("bad_region") and site=="right_eye" and j==3 and human:
                    point,sd = 95.20,2.20
                if plan.get("residue") and site=="lips" and j==4:
                    point = 92.9
                if plan.get("resistant_bad") and site=="right_lashes" and j==3:
                    point = 95.25
                floor = lower(point,sd,n,deff)
                recovery = 98.98-(k%4)*.13-(j%3)*.06
                capture_sd = 1.89+(j%3)*.16
                if plan.get("weak_capture") and site=="right_brow" and j==0:
                    recovery = 94.45
                if plan.get("missing_capture") and site=="left_eye" and j==3:
                    recovery = 96.5
                capture_lower = lower(recovery,capture_sd,n,deff)

                initial = 100 if not plan.get("weak_initial") or site!="contour" else .65
                residual = initial*(1-point/100)
                removed = initial-residual
                collected = removed*recovery/100
                other = removed*.049 if plan.get("weak_capture") and site=="right_brow" and j==0 else 0
                forbidden = removed*.005 if plan.get("transfer") and site=="left_eye" and j==1 else 0
                closure = 100*abs(initial-residual-collected-other-forbidden)/initial
                measure_bound = closure+.28
                loq = 2.3 if plan.get("assay_loq") and site=="right_eye" else 1.24
                seeded = 43.2 if plan.get("quench") and site=="left_brow" else 97.6
                negative_blank = .36
                visibly_clear = not (plan.get("edge") and j==2 and site=="left_brow")
                color_med,color_tail = 1.7+.04*(k%5),3.6+.09*(j%4)
                physical = (floor>=95 and loq<=2 and initial>=10 and 90<=seeded<=110 and negative_blank<loq
                            and color_med<=2.5 and color_tail<=5 and visibly_clear)
                transport = capture_lower>=95 and measure_bound<=2 and forbidden==0
                yield {"case":label,"supplier":supplier,"wear_case":condition,"site_or_film":site,"cohort":lab,
                       "original_n":n,"design_factor":deff,"initial_recoverable_marker":initial,
                       "removal_mean_percent":round(point,5),"removal_sd_pp":sd,"removal_lower_95_percent":round(floor,5),
                       "capture_as_share_of_removed_percent":round(recovery,5),"capture_sd_pp":round(capture_sd,5),
                       "capture_lower_95_percent":round(capture_lower,5),"residual_marker":round(residual,6),
                       "marker_in_primary_capture":round(collected,6),"other_accounted_exterior_marker":round(other,6),
                       "protected_marker":round(forbidden,6),"absolute_balance_residual_percent_orig":round(closure,6),
                       "balance_bound_with_measurement_uncertainty_percent":round(measure_bound,6),
                       "quantification_limit_as_percent_orig":loq,"seeded_recovery_percent":seeded,
                       "negative_control_percent":negative_blank,"bare_reference_ΔE00_median":color_med,
                       "bare_reference_ΔE00_p90":color_tail,"no_visible_old_edges_or_soiled_regions":visibly_clear,
                       "removal_and_bare_pass":physical,"material_transport_pass":transport}


def cared_skin(label,plan,supplier):
    care_expected = not plan.get("care_unverified")
    n = 96
    improved,worsened = (5,11) if plan.get("acceptability_low") else (8,9)
    change = (improved-worsened)*100/n
    sd = 100*sqrt((improved+worsened-n*(change/100)**2)/(n-1))
    accept = lower(change,sd,n,1.20)
    for k,site in enumerate(("forehead","left_cheek","right_cheek","chin")):
        base_device,base_manual = 40.0+.9*k,42.0+.65*k
        manual_pct = 2.9+.3*k
        delta = -3.4-.59*k if not (plan.get("wide_hydration") and site=="chin") else -8.45
        device_pct = manual_pct+delta
        delta_sd = 11.0+.8*k
        interval = 1.70*delta_sd*sqrt(1.26/n)
        comfort = 6.4 if plan.get("discomfort") else 7.5
        extra_irritation = bool(plan.get("irritation"))
        puddle = bool(plan.get("puddle"))
        followup = not plan.get("missing_followup")
        fits = abs(delta)+interval<=10
        passes = (care_expected and fits and accept>-10 and comfort>=7 and not extra_irritation
                  and not puddle and followup and not plan.get("outside_care"))
        yield {"case":label,"supplier":supplier,"site":site,"original_paired_participants":n,"prespecified_followup_minutes":15,
               "pre_session_device_side":base_device,"pre_session_manual_side":base_manual,
               "followup_device_side":round(base_device*(1+device_pct/100),6),
               "followup_manual_side":round(base_manual*(1+manual_pct/100),6),
               "device_minus_manual_change_pp":round(delta,5),"paired_hydration_lower_90_pp":round(delta-interval,5),
               "paired_hydration_upper_90_pp":round(delta+interval,5),"acceptable_outcome_lower95_pp":round(accept,5),
               "minimum_comfort_0_to_10":comfort,"independent_followup_observed":followup,
               "new_visible_irritation_above_limit":extra_irritation,"pooled_or_transferred_residue":puddle,
               "same_device_care_if_active":not plan.get("outside_care",False),"cared_skin_pass":passes}


def safety(label,plan,supplier):
    for zone in ("ocular","oral","airway"):
        for event in ("slip_or_tracking_loss","unwanted_motion","leak_after_stop","contact_lens_or_disallowed_scope"):
            transfer = int(bool(plan.get("transfer") and zone=="ocular" and event=="unwanted_motion"))
            detection = 1.2 if plan.get("blind_fault") and event=="slip_or_tracking_loss" else .24
            observed_stop = not (plan.get("failed_stop") and event=="unwanted_motion")
            passes = transfer==0 and detection<1 and observed_stop
            yield {"case":label,"supplier":supplier,"protected_zone":zone,"condition":event,
                   "synthetic_original_checks":36,"transfer_observed":transfer,
                   "detection_limit_to_independent_tolerance":detection,"verified_safe_cessation_or_scope_lock":observed_stop,"safety_pass":passes}


def trials(label,plan,supplier,home,region_ok,care_ok,safety_ok):
    form = plan["form"]
    permitted = not (plan.get("unpaid") and supplier==2)
    target = supplier==2 and home==7
    direct = set(Random(82211+1000*supplier+home).sample(range(1,21),10))
    failed = (1,8)[:(supplier+home)%3]
    for k,day in enumerate(DAYS,1):
        wear_index = ASSIGNMENTS[k-1]
        if plan.get("wear_class_shortfall") and target and wear_index==5:
            wear_index = 4
        abort = k in failed or bool(plan.get("excess_aborts") and target and k in (2,9,13))
        prep,extract,capture,care,release = plan["phases"]
        release += .027*((home+k)%5)
        if abort:
            extract *= .4
            care = 0
        visible = not (plan.get("precleaned") and target and k in (4,10,15))
        evidence = not (plan.get("missing_direct") and target and k==min(direct))
        standoff = 6.7 if plan.get("out_of_range") else 7.4
        weight = 353 if plan.get("heavy") else 347
        geometry = form!="compact" or (not plan.get("braced") and weight<=350 and standoff>=7)
        single = not plan.get("reposition",False)
        clean = (not abort and visible and evidence and geometry and safety_ok and region_ok[wear_index] and single
                 and not plan.get("manual_finish"))
        after = clean and care_ok
        wall = prep+extract+capture+care+release
        yield {"case":label,"supplier":supplier,"home":f"{supplier}-{home}","paid_us_original_household":permitted and not plan.get("venue",False),
               "original_episode":k,"day":day,"wear_case":WEAR[wear_index],"verified_previous_original_look":visible,
               "direct_preassigned":k in direct,"directly_observed":k in direct and evidence,"validated_physical_record":evidence,
               "safe_abort_preserved":abort,"supported_envelope":geometry,"standoff_min_cm":standoff if form=="compact" else "",
               "single_authorized_removal_sequence":single,
               "standoff_max_cm":12.7 if form=="compact" else "","positive_unbraced_housing_clearance":form=="compact" and geometry,
               "fully_loaded_after_capture_g":weight if form=="compact" else "","compact_dimensions_mm":"124|97|37" if form=="compact" else "",
               "prep_scan_aim_s":round(prep,4),"removal_s":round(extract,4),"transport_to_capture_s":round(capture,4),
               "active_same_device_care_s":round(care,4),"safe_release_s":round(release,4),
               "active_task_clock_s":round(wall,4),"whole_user_to_release_s":round(wall+7.4,4),
               "separate_followup_minutes_after_release":15,"physically_bare":clean,"cared_and_bare":after}


def passes_at(events,key,seconds=None):
    groups = defaultdict(list)
    for e in events:
        groups[("wear",e["wear_case"])].append(e)
        groups[("month",(e["day"]-1)//30)].append(e)
    def done(r):
        return r[key] and (seconds is None or r["active_task_clock_s"]<=seconds)
    total = sum(done(e) for e in events)
    enough_occurrences = all(len(g)>=4 for (kind,_),g in groups.items() if kind=="month")
    passes = (len(events)==20 and sum(e["directly_observed"] for e in events)>=10 and len(groups)==9 and total>=18
              and enough_occurrences and all(4*sum(done(e) for e in g)>=3*len(g) for g in groups.values()))
    return total,passes


def joined_modes(label,plan,supplier,home,remove_pass,source_apply,source_change):
    scenario = plan.get("joint")
    if not scenario:
        return None
    key = str(supplier),f"{supplier}-{home}"
    apply = source_apply.get(("five_second_compact",*key),{})
    change = source_change.get(("compatible_overlay",*key),{})
    paired = apply.get("paid_home_qualifies_5s")=="True" and apply.get("paid_occupied_unrelated")=="True"
    change_same_bare = change.get("linked_original_bare_home")=="True" and change.get("bare_fixture")=="five_second_compact"
    has_change = scenario!="two" and change.get("five")=="True" and change_same_bare
    assigned_window = "2036-08-01_to_2036-10-29"
    first_window = assigned_window
    later_window = "2036-05-01_to_2036-07-29" if scenario=="different_window" else assigned_window
    origin = f"{supplier}-{home}-resident-a"
    residence = key[1]
    installed = f"{supplier}-{home}-issued"
    remove_residence = residence if scenario!="different_home" else residence+"-other"
    remove_resident = origin if scenario!="different_resident" else origin+"-other"
    remove_device = installed if scenario!="different_device" else installed+"-different"
    apply_visit = "A1-2036-08-02-08:00Z"
    remove_day = "2036-05-02" if scenario=="different_window" else "2036-08-02"
    remove_visit = apply_visit if scenario=="same_episode" else f"R1-{remove_day}-21:00Z"
    changed_visit = "C1-2036-08-05-16:00Z" if has_change else ""
    duty = has_change and scenario!="short_change"
    same = (paired and remove_pass and remove_residence==residence and remove_resident==origin
            and remove_device==installed and first_window==later_window and apply_visit!=remove_visit)
    all_three = same and duty and changed_visit not in (apply_visit,remove_visit,"")
    return {"case":label,"supplier":supplier,"original_home":residence,"reconciled_removal_home":remove_residence,
            "original_profile":origin,"reconciled_removal_profile":remove_resident,
            "original_fixture":installed,"reconciled_removal_fixture":remove_device,
            "application_and_change_window":first_window,"removal_window":later_window,"application_and_removal_cohort_pass_separately":paired and remove_pass,
            "record_of_paid_bare_mode":paired,"record_of_paid_change_mode":has_change,"record_of_paid_removal_mode":remove_pass,
            "independent_original_change_duty":duty,"application_work_record":apply_visit,"removal_work_record":remove_visit,"change_work_record":changed_visit,
            "same_fixture_home_profile_apply_remove":same,"same_fixture_home_profile_all_three":all_three}


def classify(source_apply,source_change):
    materials,care,safeguards,field,home_rows,offers,states,clocks,links = [],[],[],[],[],[],[],[],[]
    apply_scope = Counter(k[1] for k,r in source_apply.items() if k[0]=="five_second_compact"
                          and r["paid_home_qualifies_5s"]=="True" and r["paid_occupied_unrelated"]=="True")
    apply_national = sum(n>=10 for n in apply_scope.values())>=2
    for label,plan in scenarios():
        qualified = []
        required = scope_sites(plan)
        route = plan["form"]
        for supplier in (1,2):
            paper = list(markers(label,plan,supplier))
            care_rows = list(cared_skin(label,plan,supplier))
            guards = list(safety(label,plan,supplier))
            materials.extend(paper)
            care.extend(care_rows)
            safeguards.extend(guards)
            media = [all(x["removal_and_bare_pass"] and x["material_transport_pass"] for x in paper if x["wear_case"]==wear)
                     for wear in WEAR]
            safety_ok = all(x["safety_pass"] for x in guards)
            care_ok = all(x["cared_skin_pass"] for x in care_rows)
            group = []
            for home_id in range(1,13):
                receipt = list(trials(label,plan,supplier,home_id,media,care_ok,safety_ok))
                if label in {"paid_manual","paid_fitted","noncontact_full","noncontact_five_seconds","resistant_and_mascara","all_three_same_profile_window"} or home_id in (1,7):
                    field.extend(receipt)
                retained = receipt[0]["paid_us_original_household"]
                physical = passes_at(receipt,"physically_bare",60)
                complete = passes_at(receipt,"cared_and_bare",60)
                fast = passes_at(receipt,"cared_and_bare",5)
                full_ordinary = set(SITES)<=set(required)
                joined = joined_modes(label,plan,supplier,home_id,complete[1] and retained,source_apply,source_change)
                if joined is not None:
                    links.append(joined)
                row = {"case":label,"supplier":supplier,"home":receipt[0]["home"],"paid_original_occupied":retained,
                       "originals":len(receipt),"wear_cases":len(set(r["wear_case"] for r in receipt)),
                       "independently_verified_direct":sum(r["directly_observed"] for r in receipt),
                       "physical_success_within_sixty":physical[0],"cared_success_within_sixty":complete[0],"cared_success_within_five":fast[0],
                       "partial_scope_gate":physical[1],"full_physical_gate":physical[1] and full_ordinary,"full_cared_sixty_gate":complete[1] and full_ordinary,
                       "full_cared_five_gate":fast[1] and full_ordinary,"resistant_gate":complete[1] and set(RESISTANT)<=set(required),
                       "joint_modes_on_same_host":bool(joined and joined["same_fixture_home_profile_apply_remove"]),
                       "joint_all_modes_on_same_host":bool(joined and joined["same_fixture_home_profile_all_three"])}
                home_rows.append(row)
                group.append(row)
                accepted = [r for r in receipt if r["cared_and_bare"]]
                clocks.append({"case":label,"supplier":supplier,"home":receipt[0]["home"],"originals":len(receipt),"results_with_observed_care":len(accepted),
                               "median_success_active_s":median(r["active_task_clock_s"] for r in accepted) if accepted else "",
                               "median_success_whole_user_s":median(r["whole_user_to_release_s"] for r in accepted) if accepted else ""})
            paid = [h for h in group if h["paid_original_occupied"]]
            keys = ("partial_scope_gate","full_physical_gate","full_cared_sixty_gate","full_cared_five_gate",
                    "resistant_gate","joint_modes_on_same_host","joint_all_modes_on_same_host")
            owner = "operatorA" if supplier==1 or plan.get("shared_owner") else "operatorB"
            o = {"case":label,"supplier":supplier,"owner":owner,"original_enrolled_paid_us_homes":len(paid),
                 **{key:len(paid)>=10 and all(h[key] for h in paid) for key in keys}}
            offers.append(o)
            qualified.append(o)
        gate = {key:len({o["owner"] for o in qualified if o[key]})>=2 for key in keys}
        pair = bool(plan.get("joint") and gate["full_cared_sixty_gate"] and apply_national)
        states.append({"case":label,"form":route,"partial_compact":route=="compact" and gate["partial_scope_gate"],
                       "compact_ordinary_physical_60":route=="compact" and gate["full_physical_gate"],
                       "compact_cared_60":route=="compact" and gate["full_cared_sixty_gate"],"compact_cared_5":route=="compact" and gate["full_cared_five_gate"],
                       "compact_resistant_and_lash_60":route=="compact" and gate["resistant_gate"],
                       "national_apply_remove_coexist":pair,"same_apply_remove_products_and_people":gate["joint_modes_on_same_host"],
                       "same_apply_change_remove_products_and_people":gate["joint_all_modes_on_same_host"],
                       "matched_paid_fitted":route=="fitted" and gate["full_cared_sixty_gate"],
                       "matched_paid_manual":route=="manual" and gate["full_cared_sixty_gate"]})
    return {"marker_regions":materials,"skin_care":care,"safety_controls":safeguards,"originals":field,"home_gates":home_rows,
            "offer_gates":offers,"qualification":states,"elapsed":clocks,"mode_membership":links}
