"""Replay original whole-look trials, separate treatment clocks and scope gates."""

from collections import Counter, defaultdict
from math import ceil
from random import Random
from statistics import median


REGIONS = ("complexion","contour","left_brow","right_brow","left_eye","right_eye","lips")
CRISP = ("left_brow","right_brow","left_eye","right_eye","lips")
STYLES = ("subtle_defined","formal_bold","stage_contrast")
DAYS = (2,6,9,15,19,23,28,33,38,42,47,51,57,62,66,71,76,80,84,89)
EYES = {"left_eye","right_eye"}

ROUTES = {
    "single_region":{"form":"single_region","components":(1.20,8.50,0.40),"neutral":9.5},
    "staged":{"form":"staged","components":(8.80,78.0,6.40),"neutral":19.0},
    "closed_fixture":{"form":"fixture","components":(.25,3.65,.43),"neutral":18.5,"reveal":4.3},
    "relaxed_compact":{"form":"compact","components":(3.20,31.50,5.80),"neutral":5.0},
    "five_second_compact":{"form":"compact","components":(.76,2.84,.49),"neutral":4.1},
    "three_second_compact":{"form":"compact","components":(.37,1.86,.31),"neutral":3.9},
}


def trials():
    yield from ROUTES.items()
    yield "fixture_release_requires_power",{**ROUTES["closed_fixture"],"unsafe_release":True}
    origin = ROUTES["five_second_compact"]
    changes = {
        "validated_lash_branch":{"lash_validated":True},
        "look_scan_before_pass":{"components":(2.06,2.84,.49)},
        "finish_stabilizes_after_deadline":{"components":(.76,2.84,1.99)},
        "selected_pixels_only":{"poor_patches":"left_eye"},
        "weighted_coverage_shortfall":{"poor_patches":"contour"},
        "outside_color_limit_in_one_light":{"poor_color":"lips"},
        "missed_crisp_edge":{"poor_edge":True},
        "below_blinded_acceptability":{"poor_wear":True},
        "render_without_physical_deposit":{"no_deposit":True},
        "one_safety_transfer_detected":{"off_target":True},
        "detection_limit_unverified":{"weak_detection":True},
        "post_cutoff_exposure_unresolved":{"post_stop_unresolved":True},
        "ocular_stop_fails_on_lost_tracking":{"lost_tracking":True},
        "safety_event_pending":{"event_pending":True},
        "freehand_contacts_housing":{"touch":True},
        "emitter_leaves_distance_envelope":{"range_error":True},
        "active_base_or_brace":{"brace":True},
        "outside_mass":{"heavy":True},
        "outside_dimension":{"wide":True},
        "second_user_command":{"restart":True},
        "intentional_retreat_and_reaim":{"retreat":True},
        "second_consumable_swap":{"swap":True},
        "unplanned_correction":{"touchup":True},
        "requires_manual_primer":{"primer":True},
        "missing_direct_inspection":{"missing_direct":True},
        "unverified_unobserved_attempt":{"missing_crosscheck":True},
        "weak_style_with_18_of_20":{"style_shortfall":True},
        "missing_original_attempt":{"missing_attempt":True},
        "shared_controlling_supplier":{"shared_parent":True},
        "second_offer_unpaid":{"unpaid":True},
        "too_few_original_adults":{"small_enrollment":True},
    }
    for tag,options in changes.items():
        yield tag,{**origin,**options}


def near_rank(values,q):
    return sorted(values)[ceil(len(values)*q)-1]


def regional_traces(name,route):
    for supplier in (1,2):
        for j,style in enumerate(STYLES):
            for i,region in enumerate(REGIONS):
                if route["form"]=="single_region" and region not in {"left_brow","right_brow"}:
                    continue
                missing = 4+(i+2*j+supplier)%3
                if route.get("poor_patches")==region and j==1:
                    missing = 12
                valid = not route.get("no_deposit")
                d65,indoor,edges = [],[],[]
                for patch in range(100):
                    deposited = valid and patch>=missing
                    color_a = 1.08+.022*(patch%45)+.021*i+.048*j
                    color_b = color_a+.20
                    if route.get("poor_color")==region and j==2 and 6<=patch<20:
                        color_b = 5.65
                    displacement = .61+.019*(patch%45)+.045*j
                    if route.get("poor_edge") and region=="right_brow" and j==1 and patch<14:
                        displacement = 2.31
                    d65.append(color_a if deposited else 12)
                    indoor.append(color_b if deposited else 12)
                    # Boundary landmarks are a separate predeclared original sample.
                    edges.append(displacement)
                median_a,median_b = median(d65),median(indoor)
                p90a,p90b = near_rank(d65,.9),near_rank(indoor,.9)
                p95 = near_rank(edges,.95) if region in CRISP else None
                intended_finish = valid
                coverage = 100-missing if valid else 0
                qualifies = (coverage>=90 and max(median_a,median_b)<=2.5 and max(p90a,p90b)<=5
                            and (p95 is None or p95<=2) and intended_finish)
                yield {"case":name,"supplier":supplier,"style":style,"anatomical_target":region,
                       "original_area_equal_tiles":100,"tiles_uncovered_or_without_qualified_pigment":100-coverage,
                       "independently_verified_deposition_percent":coverage,"ΔE00_median_daylight":round(median_a,4),
                       "ΔE00_p90_daylight":round(p90a,4),"ΔE00_median_indoor":round(median_b,4),"ΔE00_p90_indoor":round(p90b,4),
                       "original_crisp_landmarks":100 if p95 is not None else 0,
                       "boundary_displacement_p95_mm":round(p95,4) if p95 is not None else "",
                       "intended_gradient_contrast_or_finish":intended_finish,"target_gate":qualifies}


def safety_trials(name,route):
    for supplier in (1,2):
        conditions = ("normal_motion","abrupt_motion","blink_or_pose_loss","optical_obscuration","consumable_fault","user_stop")
        for condition in conditions:
            for zone in ("ocular","airway","oral"):
                exposure = int(route.get("off_target",False) and zone=="ocular" and condition=="blink_or_pose_loss")
                level_fraction = 1.2 if route.get("weak_detection") and zone=="airway" else .24
                cutoff_residue_checked = not (route.get("post_stop_unresolved") and condition=="consumable_fault")
                monitored_stop = not (route.get("lost_tracking") and condition=="blink_or_pose_loss")
                safe_release = not route.get("unsafe_release",False)
                safety_issue = bool(route.get("event_pending"))
                passes = exposure==0 and level_fraction<1 and cutoff_residue_checked and monitored_stop and safe_release and not safety_issue
                yield {"case":name,"supplier":supplier,"fault_scope":condition,"zone":zone,
                       "synthetic_original_independent_opportunities":84 if condition=="normal_motion" else 36,
                       "detected_prohibited_transfers":exposure,"detection_limit_to_independently_qualified_tolerance":level_fraction,
                       "final_residue_after_stop_characterized":cutoff_residue_checked,"independent_mechanical_or_local_stop":monitored_stop,
                       "fitted_safe_positive_release":safe_release,
                       "unresolved_credible_serious_concern":safety_issue,"fault_scope_pass":passes}


def style_at(i,route):
    if route.get("style_shortfall"):
        if i in (1,6,12,18):
            return STYLES[0]
        return STYLES[1+i%2]
    return STYLES[(i-1)%3]


def episodes(name,route,supplier,home):
    form = route["form"]
    direct = set(Random(27299+1000*supplier+home).sample(range(1,21),10))
    true_pass_count = 18+(home+supplier)%3
    critical = supplier==2 and home==8
    for attempt,day in enumerate(DAYS,1):
        uncertainty = .028*((attempt+home)%5)
        if route.get("missing_attempt") and critical and attempt==13:
            continue
        expires = attempt in (4,11)[:20-true_pass_count]
        if route.get("style_shortfall") and critical:
            expires = attempt in (6,12)
        first,deposit,settle = route["components"]
        if expires:
            deposit *= .4
            settle = 0
        elapsed = first+deposit+settle+uncertainty
        scan = first if form=="compact" else 0
        other_setup = first-scan
        treatment = elapsed
        reveal = route.get("reveal",0)
        full = route["neutral"]+(home%4)*.41+treatment+reveal
        direct_present = not (route.get("missing_direct") and critical and attempt==min(direct))
        has_color_time_record = direct_present and not (
            route.get("missing_crosscheck") and critical and attempt==min(set(range(1,21))-direct))
        freehand = form=="compact" and not route.get("brace")
        mass_g = 361 if route.get("heavy") else 321
        dims = (132,96,36) if route.get("wide") else (122,96,36)
        minimum_cm = 6.8 if route.get("range_error") else 7.5
        maximum_cm = 12.6
        clearance_mm = 0 if route.get("touch") else 14
        primer = bool(route.get("primer"))
        bare = not primer
        single_command = not route.get("restart")
        uninterrupted = single_command and not (route.get("retreat") or route.get("swap"))
        touchup = bool(route.get("touchup"))
        original_result = has_color_time_record and not expires and not touchup and not route.get("no_deposit")
        compact_form = (freehand and mass_g<=350 and all(a<=b for a,b in zip(dims,(130,110,40),strict=True))
                        and minimum_cm>=7 and maximum_cm<=13 and clearance_mm>0 and bare and uninterrupted)
        treatment_form = compact_form if form=="compact" else bare if form in {"staged","fixture"} else True
        wear_accepted = (85 if route.get("poor_wear") else 96)
        valid = original_result and treatment_form and wear_accepted>=90
        yield {"case":name,"supplier":supplier,"home":f"{supplier}-{home}","style":style_at(attempt,route),
               "operator":"lay_self" if home%2 else "trained_consenting_helper",
               "fit_stratum":"geometry_and_skin_a" if home<=6 else "geometry_and_skin_b",
               "original_index":attempt,"original_day":day,"direct_preassigned":attempt in direct,
               "directly_observed":attempt in direct and direct_present,"independent_physical_time_color_record":has_color_time_record,
               "safe_stop":expires,"required_priming":primer,"touchup":touchup,"single_command":single_command,"uninterrupted_pass":uninterrupted,
               "freehand":bool(freehand),"operating_mass_g":mass_g if form=="compact" else "",
               "length_mm":dims[0] if form=="compact" else "","width_mm":dims[1] if form=="compact" else "",
               "thickness_mm":dims[2] if form=="compact" else "","emitter_to_face_min_cm":minimum_cm if form=="compact" else "",
               "emitter_to_face_max_cm":maximum_cm if form=="compact" else "","nearest_housing_gap_mm":clearance_mm if form=="compact" else "",
               "task_specific_scan_seconds":round(scan,3),"other_task_preparation_seconds":round(other_setup,3),
               "active_material_seconds":round(deposit,3),"stabilization_seconds":round(settle+uncertainty,3),
               "treatment_or_primary_clock_seconds":round(treatment,3),"handling_to_end_of_attempt_seconds":round(full,3),
               "handling_to_accepted_reveal_seconds":round(full,3) if valid else "",
               "rate_of_accepted_untouched_15min_observations":wear_accepted,
               "valid_session_base":valid,"qualifies_3s":valid and form=="compact" and elapsed<=3,
               "qualifies_5s":valid and form in {"compact","fixture"} and elapsed<=5,
               "qualifies_60s":valid and form=="compact" and elapsed<=60,
               "qualifies_staged":valid and form=="staged" and elapsed<=120,
               "qualifies_single_region":valid and form=="single_region"}


def home_qualifies(receipts,key,region_pass,safety_pass):
    if len(receipts)!=20 or not region_pass or not safety_pass:
        return False
    if sum(r["directly_observed"] for r in receipts)<10:
        return False
    groups = defaultdict(list)
    for r in receipts:
        groups[("style",r["style"])].append(r)
        groups[("interval",(r["original_day"]-1)//30)].append(r)
    if len(groups)!=6:
        return False
    passes = lambda rs: sum(r[key] for r in rs)
    return passes(receipts)>=18 and all(len(g)>=4 and passes(g)*4>=3*len(g) for g in groups.values())


def score():
    regional, safety, original, household, suppliers, summary, timing = [],[],[],[],[],[],[]
    phase_flags = ("qualifies_3s","qualifies_5s","qualifies_60s","qualifies_staged","qualifies_single_region")
    for name,route in trials():
        region_rows = list(regional_traces(name,route))
        safety_rows = list(safety_trials(name,route))
        regional.extend(region_rows)
        safety.extend(safety_rows)
        cohort = []
        trial_originals = []
        for supplier in (1,2):
            regions_ok = all(r["target_gate"] for r in region_rows if r["supplier"]==supplier)
            safety_ok = all(r["fault_scope_pass"] for r in safety_rows if r["supplier"]==supplier)
            paid = not (route.get("unpaid") and supplier==2)
            n = 42 if not route.get("small_enrollment") else 28
            offer_homes = []
            offer_originals = []
            for home in range(1,13):
                receipts = list(episodes(name,route,supplier,home))
                offer_originals.extend(receipts)
                counts = {k:sum(r[k] for r in receipts) for k in phase_flags}
                gates = {f"paid_home_{k}":home_qualifies(receipts,k,regions_ok,safety_ok) for k in phase_flags}
                by_style = Counter(r["style"] for r in receipts)
                by_interval = Counter((r["original_day"]-1)//30 for r in receipts)
                row = {"case":name,"supplier":supplier,"home":receipts[0]["home"],"paid_occupied_unrelated":paid,
                       "fit_stratum":receipts[0]["fit_stratum"],"originals_observed":len(receipts),
                       "original_directly_observed":sum(r["directly_observed"] for r in receipts),
                       "min_original_style_count":min(by_style.values()),"min_original_interval_count":min(by_interval.values()),
                       **counts,**gates}
                household.append(row)
                offer_homes.append(row)
                if name in ROUTES or home in (1,8):
                    original.extend(receipts)
            cfg = {"case":name,"supplier":supplier,"owner":1 if route.get("shared_parent") else supplier,
                   "original_paid_homes":len(offer_homes) if paid else 0,"independently_enrolled_adults":n,
                   "graded_targets_pass":regions_ok,"independent_safety_pass":safety_ok}
            for k in phase_flags:
                cfg[k] = (paid and len(offer_homes)>=10 and len({r["fit_stratum"] for r in offer_homes})>=2
                          and all(r[f"paid_home_{k}"] for r in offer_homes))
            suppliers.append(cfg)
            cohort.append(cfg)
            trial_originals.extend(offer_originals)

        aggregate = {
            k:sum(r["independently_enrolled_adults"] for r in cohort)>=60 and len({r["owner"] for r in cohort if r[k]})>=2
            for k in phase_flags
        }
        strict = aggregate["qualifies_5s"] and route["form"]=="compact"
        summary.append({"case":name,"form":route["form"],"paid_single_region":aggregate["qualifies_single_region"],
                        "paid_staged_two_minute":aggregate["qualifies_staged"],"paid_fitted_five_second_treatment":aggregate["qualifies_5s"] and route["form"]=="fixture",
                        "paid_compact_sixty_seconds":aggregate["qualifies_60s"],"paid_compact_five_seconds":strict,
                        "paid_compact_three_seconds":aggregate["qualifies_3s"],"paid_compact_verified_lash":strict and bool(route.get("lash_validated"))})
        for mode in ("lay_self","trained_consenting_helper"):
            samples = [r for r in trial_originals if r["operator"]==mode]
            assessable = [r for r in samples if r["valid_session_base"]]
            clock = [r["treatment_or_primary_clock_seconds"] for r in assessable]
            whole = [r["handling_to_accepted_reveal_seconds"] for r in assessable]
            timing.append({"case":name,"operator":mode,"originals":len(samples),"treatment_median_s":median(clock) if clock else "",
                           "treatment_p90_s":near_rank(clock,.9) if clock else "","whole_user_median_s":round(median(whole),3) if whole else "",
                           "whole_user_p90_s":near_rank(whole,.9) if whole else "","originals_with_an_observed_reveal":len(assessable)})
    return {"region_results":regional,"safety_controls":safety,"household_trials":original,"home_gates":household,
            "offer_gates":suppliers,"qualification":summary,"elapsed":timing}
