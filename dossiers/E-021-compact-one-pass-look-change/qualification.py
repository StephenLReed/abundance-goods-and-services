"""Replay paired Compact enrollment, visible change and recovered-marker evidence."""

from collections import Counter, defaultdict
from math import ceil
from random import Random
from statistics import median

REGIONS = ("complexion","contour","left_brow","right_brow","left_eye","right_eye","lips")
CRISP = set(REGIONS[2:])
DIRECTIONS = ("day_to_evening","evening_to_day","soft_to_defined","defined_to_soft","camera_to_vivid","vivid_to_camera")
FAMILIES = ("day_evening","soft_defined","camera_vivid")
LIGHTENED = ("left_eye","lips","complexion","right_brow","lips","left_eye")
DAYS = (1,5,9,13,17,21,27,32,36,40,44,48,53,57,61,65,70,75,81,87)
PARENT = {"five":"five_second_compact","sixty":"relaxed_compact","three":"three_second_compact"}


def cases():
    yield "staged",{"mode":"staged","parent":"none","scan":12.0,"deposit":43.0,"settle":7.4,"manual_clear":79.0}
    overlay = {"mode":"overlay","parent":"five","scan":.64,"deposit":2.74,"settle":.66}
    slower = {**overlay,"parent":"sixty","scan":3.3,"deposit":34.8,"settle":5.5}
    local = {**overlay,"mode":"recover_local","deposit":1.64,"settle":.43}
    serial = {**local,"mode":"recover_serial","deposit":1.64,"settle":.53}
    yield "compatible_overlay",overlay
    yield "relaxed_compact",slower
    yield "local_recovery",local
    yield "serial_clear_before_any_placement",serial
    yield "independent_third_party",{**overlay,"external":True}
    yield "local_recovery_and_third_party",{**local,"external":True}
    yield "three_second_overlay",{**overlay,"parent":"three","scan":.37,"deposit":1.87,"settle":.35}
    yield "unvalidated_three_second_parent",{**overlay,"parent":"five","scan":.37,"deposit":1.87,"settle":.35}
    yield "photographic_masking_claim",{**overlay,"quench":True}
    yield "removal_assay_quenched_by_new_pigment",{**local,"quench":True}
    yield "only_right_eye_residue_exceeds_cutoff",{**local,"residual_spot":True}
    yield "inadequate_quantification_limit",{**local,"poor_loq":True}
    yield "swapped_positive_recovery_control",{**local,"poor_spike":True}
    yield "fresh_product_detected_as_old_marker",{**local,"positive_blank":True}
    yield "material_missing_from_capture",{**local,"lost_capture":True}
    yield "site_deposition_precedes_local_clearance",{**local,"wrong_time":True}
    yield "timing_resolution_cannot_prove_local_order",{**local,"indeterminate_order":True}

    for name,kwargs in {
        "safety_transfer_detected":{"risk":True},
        "new_deposit_airway_transfer":{"risk_new":True},
        "old_film_safety_detection_limit":{"weak_safety_detection":True},
        "post_cancellation_residue_unresolved":{"no_post_stop":True},
        "local_cancellation_failed":{"cancel_lost":True},
        "unknown_old_product_in_original_attempt":{"unknown_origin":True},
        "task_specific_scan_omitted_from_clock":{"scan":1.82},
        "unrelated_kit_replaces_qualified_model":{"different_unit":True},
        "missing_bare_site":{"different_home":True},
        "same_parent_but_outside_current_geometry":{"range_lost":True},
        "lack_of_genuine_after_color":{"weak_change":True},
        "reverse_direction_missing_lightened_target":{"no_lightening":True},
        "changed_edge_too_small":{"weak_shape":True},
        "dark_to_light_fails":{"ghost_old_edge":True},
        "undercoverage_hidden_by_selecting_patches":{"low_coverage":True},
        "excess_transfer_at_15min":{"poor_wear":True},
        "renders_without_material_change":{"render":True},
        "second_layer_mix_not_approved":{"incompatible":True},
        "refused_supported_start":{"false_refusal":True},
        "aborted_moves_omitted":{"extra_abort":True},
        "too_few_reverse_assigned":{"one_direction":True},
        "no_repeat_second_change":{"no_repeat":True},
        "shared_control_of_formulas":{"external":True,"same_formula_parent":True},
        "unregistered_external_formula":{"external":True,"unregistered_formula":True},
        "missing_independent_original_inspection":{"missing_direct":True},
    }.items():
        yield name,{**overlay,**kwargs}


def site_evidence(label,plan):
    mode = plan["mode"]
    for supplier in (1,2):
        for d,direction in enumerate(DIRECTIONS):
            for i,region in enumerate(REGIONS):
                crisp = region in CRISP
                shape_required = region in ("left_brow","lips") if d//2==1 else region in ("left_eye","lips")
                intended_old_to_new = (8.3,4.1,8.7,8.8,10.1,9.4,11.3)[i]+.08*(d%3)
                if plan.get("weak_change") and region=="right_brow" and d==2:
                    intended_old_to_new = 6.6
                shape_fraction = 16.2 + i*.35 + .17*(d%4) if shape_required else 0
                if plan.get("weak_shape") and region=="lips" and d==2:
                    shape_fraction = 8.1
                target_lightens = region==LIGHTENED[d] and not (plan.get("no_lightening") and d==2)
                original_coverage = 96-(i+d+supplier)%3
                color_median = 1.75+.049*i+.028*d
                color_p90 = 3.26+.11*i+.047*d
                edge = 1.09+.075*i+.013*d
                if plan.get("ghost_old_edge") and target_lightens and d==3:
                    color_p90,edge = 5.7,2.6
                if plan.get("low_coverage") and d==1 and region=="right_eye":
                    original_coverage = 87
                if plan.get("render"):
                    original_coverage = 0
                actual = (original_coverage>=90 and color_median+.13<=2.5 and color_p90+.17<=5
                          and (not crisp or edge<=2) and (region=="contour" or intended_old_to_new>=7)
                          and (not shape_required or shape_fraction>=10))

                recovers = mode in {"recover_local","recover_serial","staged"}
                old = 100.0
                residual = (2.66+.19*i+.11*(d%3)) if recovers else (83.0+1.4*i)
                if plan.get("residual_spot") and region=="right_eye" and d==1:
                    residual = 5.38
                captured = old-residual-.62 if recovers else 0
                if plan.get("lost_capture") and d==1 and region=="lips":
                    captured -= 13
                loq = 5.2 if plan.get("poor_loq") else 1.18
                spike_before = 99.2
                spike_after = (45.0 if plan.get("quench") else 118.7 if plan.get("poor_spike") else 97.4)
                blank = 2.7 if plan.get("positive_blank") else .38

                local_clear = plan["scan"]+.73+i*.17
                sync_error = .025
                if mode=="recover_serial":
                    first_deposit = plan["scan"]+.73+6*.17+.13+i*.031
                elif mode=="staged":
                    local_clear = plan["scan"]+plan["manual_clear"]-4.0+i*.39
                    first_deposit = plan["scan"]+plan["manual_clear"]+i*.035
                else:
                    first_deposit = local_clear+.14
                if plan.get("wrong_time") and region=="right_eye" and d==1:
                    first_deposit = local_clear-.18
                if plan.get("indeterminate_order"):
                    sync_error = .115
                upper_res = residual+.38
                closure = abs(old-residual-captured)
                trace = (recovers and upper_res<=5 and loq<5 and 90<=spike_before<=110 and 90<=spike_after<=110
                         and blank<loq and closure<=2 and local_clear+sync_error<first_deposit-sync_error)
                yield {"case":label,"supplier":supplier,"direction":direction,"family":FAMILIES[d//2],"site":region,
                       "original_required_area_covered_percent":original_coverage,"prior_to_new_changed_patch_median_ΔE00":round(intended_old_to_new,4),
                       "shape_change_declared":shape_required,"changed_shape_area_percent":round(shape_fraction,4),
                       "declared_lightened_or_bare_looking_zone":target_lightens,"new_bare_reference_ΔE00_median_worst_light":round(color_median+.13,3),
                       "new_bare_reference_ΔE00_p90_worst_light":round(color_p90+.17,3),"edge_p95_mm":round(edge,3) if crisp else "",
                       "physical_new_result_pass":actual,"initial_recoverable_marker_normalized":old,
                       "remaining_old_marker_before_new_percent":round(residual,4),"residual_upper_bound_percent":round(upper_res,4),
                       "recovered_marker_in_capture":round(captured,4),"unaccounted_marker_fraction_percent":round(closure,4),
                       "assay_quantification_limit_percent":loq,"seeded_recovery_without_new_percent":spike_before,
                       "seeded_recovery_with_new_percent":spike_after,"old_marker_negative_control":blank,
                       "local_cleared_timestamp_s":round(local_clear,4) if recovers else "",
                       "first_new_timestamp_s":round(first_deposit,4) if recovers else "",
                       "timestamp_error_each_side_s":sync_error,"locally_verified_removal":trace}


def safety_evidence(label,plan,supplier):
    for condition in ("ordinary","abrupt_shift","blink_or_tracking_loss","partial_occlusion","local_cancel"):
        for zone in ("ocular","airway","oral"):
            old = int(bool(plan.get("risk") and zone=="ocular" and condition=="abrupt_shift"))
            new = int(bool(plan.get("risk_new") and zone=="airway" and condition=="partial_occlusion"))
            permitted = not plan.get("incompatible",False)
            threshold = 1.15 if plan.get("weak_safety_detection") and zone=="ocular" else .31
            checked_after_stop = not (plan.get("no_post_stop") and condition=="local_cancel")
            cancelled = not (plan.get("cancel_lost") and condition=="local_cancel")
            passes = old==0 and new==0 and permitted and threshold<1 and checked_after_stop and cancelled
            yield {"case":label,"supplier":supplier,"challenge":condition,"excluded_zone":zone,
                   "synthetic_original_opportunities":60 if condition=="ordinary" else 32,
                   "old_film_transfer_detected":old,"fresh_product_transfer_detected":new,
                   "detection_limit_to_independent_tolerance":threshold,"permitted_combination":permitted,
                   "measured_residue_after_stop":checked_after_stop,"verified_local_stop":cancelled,"safety_gate":passes}


def trial_rows(label,plan,supplier,home,parent_ok,site_by_direction,safety_pass):
    mode = plan["mode"]
    staged = mode=="staged"
    ids = list(DIRECTIONS)*3+list(DIRECTIONS[:2])
    # The first three pairs are immediate reversals of the preceding operation.
    direct = set(Random(13197+supplier*1000+home).sample(range(1,21),10))
    troubled = supplier==2 and home==7
    failures = (4,11)[:(home+supplier)%3]
    if plan.get("extra_abort") and troubled:
        failures = (2,6,12)
    for number,day in enumerate(DAYS,1):
        direction = ids[number-1]
        if plan.get("one_direction"):
            direction = direction.replace("evening_to_day","day_to_evening")
        sites = site_by_direction[direction]
        physical = all(x["physical_new_result_pass"] for x in sites) and any(x["declared_lightened_or_bare_looking_zone"] for x in sites)
        recovered = all(x["locally_verified_removal"] for x in sites)
        tolerance = sites[0]["timestamp_error_each_side_s"]
        clear_all = recovered and max(float(x["local_cleared_timestamp_s"])+tolerance for x in sites)<min(float(x["first_new_timestamp_s"])-tolerance for x in sites)
        begins = [float(x["first_new_timestamp_s"]) for x in sites if x["first_new_timestamp_s"]!=""]
        startup = plan["scan"]
        last_deposit = max(begins) if begins else startup+.32
        finish = last_deposit+plan["deposit"]+plan["settle"]+((number+home)%4)*.014
        repeated = number in (2,4,6) and not plan.get("no_repeat") and not plan.get("one_direction")
        paired_host = not staged and not (plan.get("different_unit") or plan.get("different_home") and troubled) and parent_ok
        mass = 348 if mode.startswith("recover_") else 341
        dimensions = (123,98,37)
        near_cm = 6.7 if plan.get("range_lost") else 7.4
        far_cm = 12.7
        unsupported_inside = plan.get("false_refusal") and troubled and number in (1,7,13)
        has_prior = not (plan.get("unknown_origin") and troubled and number in (2,8,14))
        counted = number not in failures and not unsupported_inside and has_prior
        observe = not (plan.get("missing_direct") and troubled and number==min(direct))
        wear = not plan.get("poor_wear")
        qualified = physical and wear and observe and counted and safety_pass
        geometry = staged or (paired_host and mass<=350 and all(x<=lim for x,lim in zip(dimensions,(130,110,40),strict=True))
                              and near_cm>=7 and far_cm<=13)
        # A fixture raises a separately audited absolute 15-minute comfort, transfer and flex record.
        qualified = qualified and geometry
        cosmetic = "internal_a"
        if plan.get("external"):
            cosmetic = "third_party_a" if ((number-1)//2)%2==0 else "third_party_b"
        if plan.get("unregistered_formula") and cosmetic=="third_party_b":
            cosmetic = "unregistered"
        qualified = qualified and cosmetic!="unregistered"
        row = {"case":label,"supplier":supplier,"home":f"{supplier}-{home}","original_index":number,"day":day,
               "transition_direction":direction,"transition_family":FAMILIES[DIRECTIONS.index(direction)//2],
               "declared_existing_formula":cosmetic,"declared_new_formula":cosmetic,
               "prior_look":direction.split("_to_")[0],"new_look":direction.split("_to_")[1],"original_verified_prior_finish":bool(has_prior),
               "physically_approved_on_existing_formulas":cosmetic!="unregistered" and not plan.get("incompatible",False),
               "same_bare_device_offer_home_link":paired_host,"supported_changed_site_geometry":geometry,
               "standoff_min_cm":near_cm if not staged else "",
               "standoff_max_cm":far_cm if not staged else "","positive_complete_housing_clearance":not staged and geometry,
               "operating_mass_g":mass if not staged else "","loaded_dimensions_mm":"|".join(map(str,dimensions)) if not staged else "",
               "activation_count":1 if not staged else 3,"prior_changes_since_bare":1 if repeated else 0,
               "linked_previous_original":number-1 if repeated else "","second_change_same_original_device":repeated,
               "direct_preassigned":number in direct,"direct_observed":number in direct and observe,
               "prior_to_new_actual":physical,"comfort_flex_texture_and_transfer_15min":wear,
               "required_subject_scope_and_detection":safety_pass,"safe_stop_or_refusal":number in failures or bool(unsupported_inside),
               "task_specific_start_s":0,"scan_seconds":startup,
               "first_fresh_deposition_s":round(min(begins) if begins else last_deposit,4),
               "end_of_stabilization_s":round(finish,4),"whole_user_reveal_seconds":round(finish+6.8,4),
               "qualified_change_result":qualified,"local_old_removal_all_sites":recovered and qualified,
               "whole_face_clear_before_fresh":clear_all and qualified}
        yield row


def grouped_validation(events,flag):
    if len(events)!=20 or sum(e["direct_observed"] for e in events)<10:
        return False
    by_family, by_period, directions = defaultdict(list),defaultdict(list),Counter()
    successes, originals = {},{}
    for e in events:
        by_family[e["transition_family"]].append(e)
        by_period[(e["day"]-1)//30].append(e)
        directions[e["transition_direction"]] += 1
        successes[e["original_index"]] = flag(e)
        originals[e["original_index"]] = e
    qualified_repeats = 0
    for e in events:
        predecessor = originals.get(e["linked_previous_original"])
        if (e["second_change_same_original_device"] and flag(e) and predecessor and flag(predecessor)
                and predecessor["new_look"]==e["prior_look"] and predecessor["declared_new_formula"]==e["declared_existing_formula"]):
            qualified_repeats += 1
    coverage = (len(by_family)==3 and len(by_period)==3 and sum(successes.values())>=18
                and all(directions[key]>=2 for key in DIRECTIONS[:4]))
    cells = list(by_family.values())+list(by_period.values())
    return coverage and qualified_repeats>=2 and all(len(group)>=4 and sum(flag(e) for e in group)*4>=3*len(group) for group in cells)


def gates(plan):
    def within(row,limit,key="qualified_change_result"):
        return row[key] and row["end_of_stabilization_s"]<=limit
    parent = plan["parent"]
    return {
        "five":lambda row:parent in {"five","three"} and within(row,5),
        "three":lambda row:parent=="three" and within(row,3),
        "sixty":lambda row:parent!="none" and within(row,60),
        "physical_five":lambda row:parent in {"five","three"} and within(row,5,"local_old_removal_all_sites"),
        "global_clear_five":lambda row:parent in {"five","three"} and within(row,5,"whole_face_clear_before_fresh"),
        "staged":lambda row:parent=="none" and within(row,180),
        "staged_measured_removal":lambda row:parent=="none" and within(row,180,"local_old_removal_all_sites"),
    }


def refusal_controls():
    for label,supported,predeclared,receipt,actual in (
        ("unknown_outside_declared_scope",False,True,True,False),
        ("third_formula_outside_declared_scope",False,True,True,False),
        ("unsupported_detected_after_eligible_assignment",False,False,True,False),
        ("supported_wrong_recognition",True,False,True,False),
        ("unsupported_device_attempted_action",False,True,False,True),
        ("negative_consent",False,True,True,False),
        ("third_layer_beyond_declared_limit",False,True,True,False),
    ):
        yield {"case":label,"supported_by_original_manifest":supported,"predeclared_exclusion":predeclared,
               "safe_refusal_observed":receipt,"physical_action_occurred":actual,
               "remains_in_original_performance_denominator":supported or not predeclared,
               "scope_management_pass":not supported and receipt and not actual}


def qualify(parent_homes, parent_offers):
    sites,rollups,originals,summary,clocks,direction_rows,formula_rows,safety_rows = [],[],[],[],[],[],[],[]
    for label,plan in cases():
        evidence = list(site_evidence(label,plan))
        sites.extend(evidence)
        checks = gates(plan)
        parent = plan["parent"]
        scaffold = PARENT.get(parent)
        mode = plan["mode"]
        paid_offers = []
        for supplier in (1,2):
            evaluated_safety = list(safety_evidence(label,plan,supplier))
            safety_rows.extend(evaluated_safety)
            safety_pass = all(r["safety_gate"] for r in evaluated_safety)
            inherited = parent_offers.get((scaffold,str(supplier)))
            parent_col = {"five":"qualifies_5s","three":"qualifies_3s","sixty":"qualifies_60s"}.get(parent)
            supplier_linked = parent=="none" or (inherited and inherited[parent_col]=="True")
            by_dir = {d:[r for r in evidence if r["direction"]==d and r["supplier"]==supplier] for d in DIRECTIONS}
            household_results = []
            actual_formula = set()
            for home in range(1,13):
                identity = str(supplier),f"{supplier}-{home}"
                bare_home = parent_homes.get((scaffold,*identity))
                home_linked = parent=="none" or bool(supplier_linked and bare_home and bare_home["paid_home_"+parent_col]=="True")
                episodes = list(trial_rows(label,plan,supplier,home,home_linked,by_dir,safety_pass))
                if label in {"compatible_overlay","local_recovery","staged","independent_third_party","three_second_overlay"} or home in (1,7):
                    originals.extend(episodes)
                scores = {key:grouped_validation(episodes,fn) for key,fn in checks.items()}
                household_results.append(scores)
                direct = sum(e["direct_observed"] for e in episodes)
                rollups.append({"case":label,"supplier":supplier,"home":identity[1],"bare_fixture":scaffold or "staged_control",
                                "original_paid_offering":True,"linked_original_bare_home":home_linked and parent!="none",
                                "original_attempts":len(episodes),"independently_observed":direct,
                                "new_look_successes":sum(e["qualified_change_result"] for e in episodes),
                                "clock_pass_five":sum(checks["five"](e) for e in episodes),**scores})
                active = [e for e in episodes if e["qualified_change_result"]]
                if active:
                    elapsed = median(e["end_of_stabilization_s"] for e in active)
                    whole = median(e["whole_user_reveal_seconds"] for e in active)
                else:
                    elapsed = whole = ""
                clocks.append({"case":label,"supplier":supplier,"home":identity[1],"original_count":len(episodes),
                               "accepted_results_for_timing":len(active),"task_clock_median_s":elapsed,"whole_user_median_s":whole})
                for direction in DIRECTIONS:
                    events = [e for e in episodes if e["transition_direction"]==direction]
                    direction_rows.append({"case":label,"supplier":supplier,"home":identity[1],"original_direction":direction,
                                           "assigned":len(events),"finished_results":sum(e["qualified_change_result"] for e in events),
                                           "within_five_s":sum(checks["five"](e) for e in events),
                                           "site_verified_removal_results":sum(e["local_old_removal_all_sites"] for e in events)})
                actual_formula.update(e["declared_existing_formula"] for e in active if e["declared_existing_formula"].startswith("third_party"))
            independent_owner = {"third_party_a":"maker_a","third_party_b":"maker_b"}
            if plan.get("same_formula_parent"):
                independent_owner["third_party_b"] = "maker_a"
            for key in sorted(actual_formula):
                formula_rows.append({"case":label,"supplier":supplier,"formula_family":key,"independent_product_controller":independent_owner[key],
                                     "was_registered_and_used_in_accepted_original":True})
            owner = inherited["owner"] if inherited else supplier
            paid_offers.append({**{key:len(household_results)>=10 and all(h[key] for h in household_results) for key in checks},
                                "owner":owner,"third_party_controllers":len({independent_owner[k] for k in actual_formula})})
        overall = {key:len({r["owner"] for r in paid_offers if r[key]})>=2 for key in checks}
        summary.append({"case":label,"mode":mode,"bare_parent":scaffold or "staged_control",
                        "paired_paid_compatible_five":overall["five"],"paired_paid_compact_sixty":overall["sixty"],
                        "paired_paid_three":overall["three"],"paired_local_physical_removal_before_new_five":overall["physical_five"],
                        "paired_whole_face_clear_before_any_new_five":overall["global_clear_five"],
                        "paired_two_independent_external_families_five":overall["five"] and all(x["third_party_controllers"]>=2 for x in paid_offers),
                        "matched_staged_180":overall["staged"],"matched_staged_local_removal_measured":overall["staged_measured_removal"]})
    return {"site_observations":sites,"home_qualification":rollups,"original_attempts":originals,"qualification":summary,
            "clocks":clocks,"directions":direction_rows,"formula_scope":formula_rows,"safety_controls":safety_rows,
            "refusals":list(refusal_controls())}
