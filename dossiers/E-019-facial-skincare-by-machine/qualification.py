"""Synthetic regional observations, original paid-home trials and scope gates."""

from collections import Counter
from math import sqrt
from random import Random


REGIONS = ("forehead","left_cheek","right_cheek","outer_nose","chin","jaw")
DAYS = (1,5,9,13,17,21,26,31,35,39,43,47,51,56,61,66,70,75,80,86)


def cases():
    return {
        "guided":{"form":"guided","automated":False},
        "cleanse_only":{"form":"open_contact","placement":False},
        "open_contact":{"form":"open_contact"},
        "central_mask_one_offer":{"form":"fitted_mask","bad_second_control":True},
        "fitted_mask":{"form":"fitted_mask"},
        "air_gap":{"form":"air_gap"},
        "jaw_subarea_missed":{"form":"fitted_mask","poor_jaw":True},
        "failed_cleanser_comparator":{"form":"fitted_mask","manual_too_weak":True},
        "removal_uncertainty":{"form":"open_contact","low_removal":True},
        "unsafe_exclusion_transfer":{"form":"fitted_mask","excluded_transfer":True},
        "undetectable_exclusion_limit":{"form":"air_gap","unverified_detection":True},
        "calibration_tone_error":{"form":"fitted_mask","poor_calibration":True},
        "unstable_second_minute":{"form":"open_contact","placement_drift":True},
        "comfort_shortfall":{"form":"fitted_mask","low_comfort":True},
        "paired_acceptability_shortfall":{"form":"open_contact","poor_acceptability":True},
        "small_second_skin_stratum":{"form":"fitted_mask","minor_stratum":True},
        "whole_clock_excluded_setup":{"form":"open_contact","large_setup":True},
        "logs_without_original_inspection":{"form":"fitted_mask","missing_direct":True},
        "gaps_in_observed_cadence":{"form":"open_contact","cadence_shortfall":True},
        "active_pass_requires_manual_help":{"form":"open_contact","manual_finishing":True},
        "refill_or_replacement_changes_configuration":{"form":"fitted_mask","other_host":True},
        "sample_excludes_safe_aborts":{"form":"fitted_mask","extra_aborts":True},
        "same_controlling_parent":{"form":"fitted_mask","shared_parent":True},
        "unpaid_clone_offer":{"form":"fitted_mask","unpaid":True},
        "likely_serious_event_pending":{"form":"fitted_mask","pending_serious":True},
        "mask_cannot_release_without_power":{"form":"fitted_mask","powered_release":True},
        "air_gap_too_small":{"form":"air_gap","weak_clearance":True},
        "air_gap_uncalibrated":{"form":"air_gap","weak_sensor":True},
        "unauthorized_profile_use":{"form":"fitted_mask","wrong_profile":True},
        "missing_privacy_evidence":{"form":"fitted_mask","missing_privacy_audit":True},
        "slow_profile_revocation":{"form":"fitted_mask","slow_revoke":True},
    }


def paired_lower(mean,sd,n,design_factor=1.2):
    # 1.70 approximates the one-sided 95% t multiplier for the planned effective n.
    return mean-1.70*sd*sqrt(design_factor/n)


def region_study(label,plan,supplier):
    n = 84
    strata = (76,8) if plan.get("minor_stratum") and supplier==2 else (46,38)
    regional_rows = []
    for i,region in enumerate(REGIONS):
        manual = (83,85,82,81,79,78)[i]
        if plan.get("manual_too_weak") and region=="outer_nose":
            manual = 69.5
        removal = (-3.4,-3.0,-4.5,-5.6,-3.2,-4.6)[i]
        if plan.get("low_removal") and region=="outer_nose":
            removal = -9.2
        sd = (12,11,12.5,13.5,12,13)[i]
        bound = paired_lower(removal,sd,n)
        calibration = 2.6 if plan.get("poor_calibration") and region=="right_cheek" else 1.6+.03*i
        cleansing = manual>=70 and bound>-10 and calibration<=2
        phantom = (96.6,96.1,95.3,94.2,94.6,94.1)[i]
        early = (95.4,94.4,93.7,93.2,94.0,93.1)[i]
        late = (94.9,94.2,93.8,92.1,92.4,92.7)[i]
        if not plan.get("placement",True):
            phantom = early = late = 0
        if plan.get("placement_drift") and region=="outer_nose":
            late = 89.1
        jaw_early = (round(early-.6,2),round(early+.6,2)) if region=="jaw" else ("","")
        jaw_late = (round(late-.6,2),round(late+.6,2)) if region=="jaw" else ("","")
        jaw_removal = (round(bound-.3,5),round(bound+.3,5)) if region=="jaw" else ("","")
        if plan.get("poor_jaw") and region=="jaw":
            jaw_late = (89.2,jaw_late[1])
        cleansing = cleansing and (region!="jaw" or min(jaw_removal)>-10)
        placement = min(phantom,early,late)>=90 and (region!="jaw" or min(*jaw_early,*jaw_late)>=90)
        regional_rows.append({"case":label,"supplier":supplier,"region":region,"original_people":n,"original_stratum_a":strata[0],
                              "original_stratum_b":strata[1],"manual_removal_percent":manual,"paired_removal_delta_pp":removal,
                              "paired_delta_sd_pp":sd,"calibration_worst_uncertainty_pp":round(calibration,2),
                              "removal_lower_95_pp":round(bound,5),"bench_coverage_in_band_percent":phantom,
                              "human_coverage_1min_percent":early,"human_coverage_10min_percent":late,
                              "jaw_left_1min_percent":jaw_early[0],"jaw_right_1min_percent":jaw_early[1],
                              "jaw_left_10min_percent":jaw_late[0],"jaw_right_10min_percent":jaw_late[1],
                              "jaw_left_removal_lower_pp":jaw_removal[0],"jaw_right_removal_lower_pp":jaw_removal[1],
                              "cleansing_region_passes":cleansing,"placement_region_passes":placement})

    improved, worsened = (2,12) if plan.get("poor_acceptability") else (4,5)
    delta = (improved-worsened)/n
    sd = sqrt(((improved+worsened)-n*delta**2)/(n-1))
    lower = 100*paired_lower(delta,sd,n)
    comfort = 6.6 if plan.get("low_comfort") else 7.4
    cohort = n>=40 and min(strata)>=10
    clinical_replay = cohort and comfort>=7 and lower>-10
    return regional_rows,clinical_replay,round(lower,5),comfort


def safety(label,plan,supplier):
    mask = plan["form"]=="fitted_mask"
    air = plan["form"]=="air_gap"
    gaps = (6.22,5.98,5.87,5.93) if air else (None,)*4
    if plan.get("weak_clearance"):
        gaps = (5.42,5.31,4.91,5.15)
    sensor = 1.1 if plan.get("weak_sensor") else .65
    transfer = 1 if plan.get("excluded_transfer") else 0
    detection = bool(not plan.get("unverified_detection"))
    approved_product = True
    manual_release = not plan.get("powered_release",False)
    pending = plan.get("pending_serious",False)
    spill = .74
    acceptable = approved_product and spill<=1 and transfer==0 and detection and not pending and manual_release
    clearance = air and min(gaps)>=5 and sensor<1
    route_qualified = clearance if air else not mask or manual_release
    return {"case":label,"supplier":supplier,"body_facing_form":plan["form"],"certified_adverse_motion_suite_run":True,
            "off_target_percent":spill,"excluded_zone_transfers_detected":transfer,"detection_limit_safety_certified":detection,
            "pending_likely_serious_device_event":bool(pending),"unpowered_removal":manual_release,"guard_test_pass":acceptable,
            "minimum_equipment_gap_mm":min(gaps) if air else "","gap_measurement_error_mm":sensor if air else "",
            "geometry_gate":bool(route_qualified)}


def home_trials(label,plan,supplier,serial):
    stratum = "easier_fit" if serial<=6 else "varied_geometry_and_skin"
    common = 18 + (serial+supplier)%3
    break_motion = serial==7 and supplier==2
    if plan.get("extra_aborts") and break_motion:
        common = 17
    inspected = set(Random(24137+1000*supplier+serial).sample(range(1,21),10))
    for number,original_day in enumerate(DAYS,1):
        day = max(31,original_day) if plan.get("cadence_shortfall") and break_motion else original_day
        direct = number in inspected
        evidence = not (plan.get("missing_direct") and break_motion and number==min(inspected))
        raw_pass = number<=common
        setup = 218 if plan.get("large_setup") and break_motion else 54+(number%4)*6
        clean = 123+(number%5)*3
        waste = 36
        apply = 69 if plan.get("placement",True) else 0
        release = 48
        second_manual = plan.get("manual_finishing") and break_motion and number<=4
        same = not (plan.get("other_host") and break_motion and number<=3)
        elapsed = setup+clean+waste+apply+release
        clean_ok = raw_pass and same and evidence and elapsed<=480
        routine = clean_ok and plan.get("placement",True) and not second_manual
        yield {"case":label,"supplier":supplier,"home":f"{supplier}-{serial}","stratum":stratum,"original_number":number,"day_of_90":day,
               "direct_preassigned":direct,"direct_completed":direct and evidence,"calibrated_original_result_present":evidence,
               "raw_clean_and_placement_observed":raw_pass,"safe_abort":not raw_pass,"same_fixture":same,
               "handoff_or_manual_finishing":bool(second_manual),"setup_seconds":setup,"cleaning_seconds":clean,
               "waste_handling_seconds":waste,"placement_seconds":apply,"safe_release_seconds":release,"full_clock_seconds":elapsed,
               "verified_cleaning":clean_ok,"verified_complete_routine":routine}


def profile_trials(label,plan,supplier,serial):
    exceptional = serial==2 and supplier==2
    wrong = plan.get("wrong_profile") and exceptional
    delay = 6.3 if plan.get("slow_revoke") and exceptional else 3.4+.1*(serial%4)
    qualified = 18+(serial+supplier)%3
    private = not (plan.get("missing_privacy_audit") and exceptional)
    return {"case":label,"supplier":supplier,"home":f"{supplier}-{serial}","consenting_profile_holders":2,
            "authorized_original_trials":20,"correct_physically_applied":qualified,"denied_or_wrong_or_revoked_originals":10,
            "unauthorized_applied":int(bool(wrong)),"revocation_stop_seconds":delay,"independent_no_reopen_audit":private,
            "private_settings_pass":qualified>=18 and not wrong and delay<=5 and private}


def score():
    region_checks,safety_checks,episodes,homes,privacy_checks,offers,summary = [],[],[],[],[],[],[]
    for label,plan in cases().items():
        scored_offers = []
        for supplier in (1,2):
            regions,comparison,lower,comfort = region_study(label,plan,supplier)
            region_checks.extend(regions)
            guard = safety(label,plan,supplier)
            safety_checks.append(guard)
            scores = []
            for serial in range(1,13):
                receipt = list(home_trials(label,plan,supplier,serial))
                if label in {"guided","open_contact","fitted_mask","air_gap"} or serial in (1,7):
                    episodes.extend(receipt)
                original_count = len(receipt)
                months = Counter((x["day_of_90"]-1)//30 for x in receipt)
                cleaned = sum(x["verified_cleaning"] for x in receipt)
                completed = sum(x["verified_complete_routine"] for x in receipt)
                direct = sum(x["direct_completed"] for x in receipt)
                status = original_count==20 and all(months[m]>=4 for m in (0,1,2)) and direct>=10
                p = profile_trials(label,plan,supplier,serial)
                privacy_checks.append(p)
                home = {"case":label,"supplier":supplier,"home":receipt[0]["home"],"stratum":receipt[0]["stratum"],
                        "paid_occupied_unrelated":not (plan.get("unpaid") and supplier==2),"first_20":original_count,
                        "originals_1_30":months[0],"originals_31_60":months[1],"originals_61_90":months[2],"direct_inspected":direct,
                        "cleaning_qualified_originals":cleaned,"complete_qualified_originals":completed,
                        "home_cleaning_gate":status and cleaned>=18,"home_two_step_gate":status and completed>=18,
                        "home_privacy_gate":p["private_settings_pass"]}
                homes.append(home)
                scores.append(home)
            scope_eligible = supplier!=2 or not plan.get("bad_second_control")
            scoped = [h for h in scores if h["paid_occupied_unrelated"]]
            documented = len(scoped)>=10 and len({h["stratum"] for h in scoped})>=2 and scope_eligible
            pass_clean = documented and guard["guard_test_pass"] and guard["geometry_gate"] and all(x["cleansing_region_passes"] for x in regions)
            pass_full = pass_clean and comparison and all(x["placement_region_passes"] for x in regions) and all(h["home_two_step_gate"] for h in scoped)
            pass_clean = pass_clean and all(h["home_cleaning_gate"] for h in scoped)
            scored = {"case":label,"supplier":supplier,"operating_parent":"operator_1" if supplier==1 or plan.get("shared_parent") else "operator_2",
                      "form":plan["form"],"paid_enrolled_homes":len(scoped),
                      "homes_with_two_step":sum(h["home_two_step_gate"] for h in scoped),
                      "cohort_acceptable_outcome_lower95_pp":lower,"minimum_comfort_0_10":comfort,
                      "cleansing_gate":pass_clean,"two_step_gate":pass_full,
                      "private_settings_gate":pass_full and all(h["home_privacy_gate"] for h in scoped)}
            offers.append(scored)
            scored_offers.append(scored)

        clean = len({x["operating_parent"] for x in scored_offers if x["cleansing_gate"]})>=2
        two = len({x["operating_parent"] for x in scored_offers if x["two_step_gate"]})>=2
        private = len({x["operating_parent"] for x in scored_offers if x["private_settings_gate"]})>=2
        auto = plan.get("automated",True)
        evidence_incomplete = bool(plan.get("unverified_detection") or plan.get("pending_serious"))
        summary.append({"case":label,"form":plan["form"],"repeat_paid_automatic_cleansing":clean and auto,
                        "automatic_cleansing_and_placement":two and auto,"fitted_active_mask":two and auto and plan["form"]=="fitted_mask",
                        "no_equipment_contact":two and auto and plan["form"]=="air_gap","private_user_settings":private and auto,
                        "matched_guided_routine":two and not auto,"independent_safety_unresolved":evidence_incomplete})
    return {"regions":region_checks,"safety":safety_checks,"home_originals":episodes,"homes":homes,
            "profile_checks":privacy_checks,"offer_gates":offers,"qualification":summary}


def natural_use(events):
    original = {(day,identifier) for day,identifier in events if 1 <= day <= 90}
    for starter in range(1,91):
        window = {(day,key) for day,key in original if starter<=day<starter+21}
        if len(window)>=6 and len({(day-starter)//7 for day,_ in window})==3:
            return True
    return False


def reach_controls():
    good = [3,4,9,10,17,20]
    variants = (
        ("qualifying_originals",good,True,True,True),
        ("only_five_uses",[3,4,9,10,17],True,True,True),
        ("six_uses_two_weeks",[3,4,5,8,9,10],True,True,True),
        ("different_appointments_on_same_day",[3,3,9,9,17,17],True,True,True),
        ("six_spread_out",[3,4,36,37,65,66],True,True,True),
        ("repeated_copy",[3,3,9,9,17,17],True,True,True),
        ("last_outside_90",[73,74,80,82,89,92],True,True,True),
        ("wrong_device_type",good,False,True,True),
        ("marketing_demo_not_natural",good,True,False,True),
        ("not_operating",good,True,True,False),
    )
    for name,days,matched,voluntary,operating in variants:
        identifiers = days if name=="repeated_copy" else range(len(days))
        passes = natural_use(zip(days,identifiers,strict=True))
        yield {"case":name,"reported_event_days":"|".join(map(str,days)),
               "meets_six_in_three_weeks":passes,"same_qualified_type":matched,"documented_natural_use":voluntary,
               "operating_equipment":operating,"counts_at_national_reach":passes and matched and voluntary and operating}
