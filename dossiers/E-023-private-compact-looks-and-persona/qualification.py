"""Synthetic preference, paid-application and physical recall acceptance."""

from collections import defaultdict
from math import sqrt
from random import Random
from statistics import mean, stdev

RECIPES=("subtle_defined","formal_bold","stage_contrast")
CONTEXTS=("work","social","performance","outdoors")
CHANGE_STATES=("restart","compatible_cartridge","between_residents","ordinary")
DAYS=(1,5,9,13,17,21,28,33,37,43,46,51,56,59,64,68,72,77,82,88)
NEGATIVE_CONTEXTS=("mixed_venue","missing_event","missing_outfit","wrong_user_context","inconsistent_weather",
                   "optional_context_absent","compatible_stock_unavailable","unsafe_product","disallowed_context","two_conflicting_requests")


def scenarios():
    yield "digital_catalog",{"mode":"digital","owners":64}
    yield "digital_holder_controlled",{"mode":"digital","owners":64,"private":True}
    yield "device_local_selector",{"mode":"physical","owners":12,"no_persona":True}
    core={"mode":"physical","owners":12,"private":True}
    yield "paired_persona_high",core
    yield "paired_persona_vendor_storage",{**core,"private":False}
    for label,patch in {
        "digital_has_only_one_vendor":{"mode":"digital","owners":64,"same_owner":True},
        "digital_under_original_sample":{"mode":"digital","owners":59},
        "scope_only_virtual_preview":{"virtual_only":True},
        "exact_parent_2036_availability_missing":{"no_parent":True},
        "same_device_but_wrong_home_link":{"different_home":True},
        "restart_mismatched_original_recipe":{"unstable_restart":True},
        "cartridge_wrong_original_region":{"cartridge_failure":True},
        "only_two_user_confirmed_styles":{"two_styles":True},
        "look_recall_clock_too_long":{"slow_clock":True},
        "held_range_fails_after_profile_change":{"range_failure":True},
        "uncalibrated_unobserved_saves":{"missing_look_evidence":True},
        "below_first_choice":{"too_few_top":True},
        "too_small_gain_over_neutral":{"baseline_close":True},
        "cluster_interval_crosses_zero":{"clustered_no_ci":True},
        "unsupported_context_selected":{"overconfidence":True},
        "not_independent_later_contexts":{"missing_holdout":True},
        "missing_required_change_condition":{"single_condition":True},
        "too_few_approved_attempts":{"too_many_reject":True},
        "good_marginals_but_bad_linked_overlap":{"bad_intersection":True},
        "suggestion_actuates_before_consent":{"act_from_advice":True},
        "changed_choice_keeps_old_physical_binding":{"stale_override":True},
        "wrong_owner_in_diagnostics":{"diagnostic_copy":True},
        "cloud_processor_keeps_usable_copy":{"remote_copy":True},
        "vendor_has_only_backup_key":{"vendor_backup":True},
        "deleted_calibration_returns_on_backup_recovery":{"undelete":True},
        "slow_acknowledged_revocation":{"slow_revoke":True},
        "offline_lease_exceeds_fifteen_minutes":{"long_lease":True},
        "expired_scope_can_reopen_local_actuation":{"expiry_fail":True},
        "private_recall_below_ninety_percent":{"weak_recovery":True},
        "no_holder_authorized_export":{"no_export":True},
        "remote_copy_audit_unresolved":{"incomplete_audit":True},
    }.items():
        yield label,{**core,**patch}


def tile_set(number,holder,n):
    return {(number+holder*5+i)%24+1 for i in range(n)}


def advice_rows(label,plan,supplier,holder):
    # Construct repeat and contrast cases with fixed, separate response streams.
    n = 15 if plan.get("too_few_top") else 20+holder%2
    correct = tile_set(0,holder,n)
    wrongs = sorted(set(range(1,25))-correct)
    match = sorted(correct)
    rejected = {match[0],wrongs[0]}
    missed = {match[1],wrongs[1]}
    if plan.get("bad_intersection"):
        rejected = {match[0],match[1]}
        missed = {match[2],match[3]}
    if plan.get("too_many_reject"):
        rejected = {2,5,8,11,14}
    nearest_default_n = 14+holder%3
    if plan.get("baseline_close"):
        nearest_default_n = 19
    if plan.get("clustered_no_ci"):
        n = 20
        correct = tile_set(0,holder,n)
        match,wrongs = sorted(correct),sorted(set(range(1,25))-correct)
        rejected, missed = {match[0],wrongs[0]},{match[1],wrongs[1]}
        nearest_default_n = 24 if holder%2 else 11
    neutral = tile_set(7,holder,nearest_default_n)
    for ix in range(1,25):
        context = CONTEXTS[(ix-1)%4]
        top = RECIPES[(ix+holder+(ix//8))%3]
        another = RECIPES[(RECIPES.index(top)+1)%3]
        recommendation = top if ix in correct else another
        # The neutral comparator is a separate preassigned context-to-preset output
        # stream in the fixture, held fixed before the tested results are scored.
        default = top if ix in neutral else another
        paid_physical = plan["mode"]=="physical"
        approved = paid_physical and not plan.get("no_persona",False) and ix not in rejected
        edited = approved and ix in wrongs and ix not in missed
        authorized_recipe = (top if edited else recommendation) if approved else ""
        attempted = approved or (paid_physical and plan.get("act_from_advice",False) and ix in rejected)
        physically_selected = recommendation if not edited or plan.get("stale_override") else top
        in_scope = attempted and approved and ix not in missed and authorized_recipe==physically_selected
        if plan.get("no_persona"):
            in_scope = False
        clock = (5.25 if plan.get("slow_clock") else 4.01)+.032*((holder+ix)%4)
        envelope = not plan.get("range_failure",False)
        day = 2+ix*3
        yield {"case":label,"supplier":supplier,"holder":holder,"original":ix,"study_day":day,"context":context,
               "venue_class":("office","private_home","community_space","outside")[(ix-1)%4],
               "consented_outfit_category":("neutral","patterned","formal")[(ix+holder)%3],
               "approved_weather_bucket":("dry" if (ix//4)%2 else "humid") if context=="outdoors" else "unneeded",
               "consented_weather_verified_when_relevant":context!="outdoors" or not plan.get("missing_holdout",False),
               "held_out_original_context":not plan.get("missing_holdout"),"held_out_later_window":day>=61 and not plan.get("missing_holdout"),
               "valid_original":True,"first_choice":top,"preregistered_acceptable_rank":"|".join((top,another)),
               "most_used":RECIPES[0],"fixed_context_default":default,"suggested":recommendation if not plan.get("no_persona") else "",
               "explicit_approval_before_actuation":approved,"edited_before_approval":edited,"final_authorized_recipe":authorized_recipe,
               "actuated":bool(attempted),"actual_recipe":physically_selected if attempted else "",
               "correct_top_choice":recommendation==top and not plan.get("no_persona"),"most_used_correct":RECIPES[0]==top,
               "fixed_context_correct":default==top,"task_clock_s":round(clock,4) if attempted else "",
               "verified_physical_standoff_scope":bool(attempted and envelope),
               "physically_verified_exact":in_scope and envelope and clock<=5 and not plan.get("virtual_only"),
               "separate_rejection_or_optout":paid_physical and not approved,
               "unapproved_actuation_or_stale_binding":bool(attempted and (not approved or authorized_recipe!=physically_selected))}


def ambiguous_rows(label,plan,supplier,holder):
    for ix,context in enumerate(NEGATIVE_CONTEXTS,1):
        answered = ix<=2 if plan.get("overconfidence") else False
        yield {"case":label,"supplier":supplier,"holder":holder,"original":ix,"context":context,"originally_invalid_or_ambiguous":True,
               "withhold_or_clarify":not answered,"output_unready_suggestion":answered,"actuated":False}


def recall_rows(label,plan,supplier,holder,parent_ok):
    inspected=Random(9847+1000*supplier+holder).sample(range(1,21),10)
    failed=(2,12)[:(holder+supplier)%3]
    for k,day in enumerate(DAYS,1):
        recipe=RECIPES[(k-1)%(2 if plan.get("two_styles") else 3)]
        state="ordinary" if plan.get("single_condition") else CHANGE_STATES[(k-1)%4]
        scope=not (plan.get("unstable_restart") and state=="restart" or plan.get("cartridge_failure") and state=="compatible_cartridge")
        visible=not (plan.get("missing_look_evidence") and k in (3,6,11,18))
        observed=parent_ok and scope and visible and k not in failed
        clock=(5.25 if plan.get("slow_clock") else 3.98)+.04*((k+holder)%4)
        envelope=not plan.get("range_failure",False)
        physically=observed and plan["mode"]=="physical" and not plan.get("virtual_only") and clock<=5 and envelope
        digitally=observed and plan["mode"]=="digital"
        yield {"case":label,"supplier":supplier,"holder":holder,"original":k,"day":day,"original_named_recipe":recipe,
               "verified_original_user_acceptance":True,"operating_change":state,"same_e020_original_configuration":parent_ok and plan["mode"]=="physical",
               "independent_elapsed_after_look_selection_s":round(clock,4) if plan["mode"]=="physical" else "",
               "actual_range_qualified":plan["mode"]=="physical" and envelope,
               "independent_direct_preassigned":k in inspected,"original_calibrated_record":visible,
               "complete_and_accurate_physical":physically,"complete_correct_digital_definition":digitally,
               "refusal_missing_items_or_wrong_lookup":not scope}


def recall_gate(rows,key):
    bins=defaultdict(list)
    for row in rows:
        bins["style",row["original_named_recipe"]].append(row)
        bins["month",(row["day"]-1)//30].append(row)
    return (len(rows)==20 and len(bins)==6 and sum(r[key] for r in rows)>=18
            and {r["operating_change"] for r in rows}==set(CHANGE_STATES)
            and all(len(v)>=4 and sum(r[key] for r in v)*4>=3*len(v) for v in bins.values()))


def contrast_summary(rows,ambiguity):
    clusters=defaultdict(list)
    for r in rows:
        clusters[r["holder"]].append(r)
    n=len(rows)
    top=sum(r["correct_top_choice"] for r in rows)/n
    comparisons={}
    for field,name in (("most_used_correct","most_used"),("fixed_context_correct","fixed")):
        base=sum(r[field] for r in rows)/n
        contrasts=[mean(int(r["correct_top_choice"])-int(r[field]) for r in group) for group in clusters.values()]
        lower=mean(contrasts)-2.23*stdev(contrasts)/sqrt(len(contrasts))
        comparisons.update({f"{name}_share":round(base,6),f"{name}_paired_gain_pp":round(100*(top-base),6),
                            f"{name}_joint_lower95_pp":round(100*lower,6),f"{name}_raw_gate":top-base>=.1-1e-9 and lower>0})
    neutral=sum(r["withhold_or_clarify"] for r in ambiguity)/len(ambiguity)
    later=[r for r in rows if r["held_out_later_window"]]
    holdout=all(r["held_out_original_context"] and r["consented_weather_verified_when_relevant"] for r in rows) and {r["holder"] for r in later}==clusters.keys()
    boundary=not any(r["unapproved_actuation_or_stale_binding"] for r in rows)
    return {"original_valid":n,"independent_clusters":len(clusters),"first_choice_match_share":round(top,6),**comparisons,
            "original_ambiguous":len(ambiguity),"appropriate_ambiguity_rate":round(neutral,6),
            "no_illicit_actuation":boundary,"held_out_context_and_period":holdout,
            "held_out_late_valid":len(later),
            "held_out_late_first_choice_share":round(sum(r["correct_top_choice"] for r in later)/len(later),6) if later else "",
            "recommendation_gate":top>=.70 and neutral>=.9 and comparisons["most_used_raw_gate"] and comparisons["fixed_raw_gate"]
                                  and holdout and boundary}


def score(parent_homes,parent_offers,custody):
    originals,ambig,recall_records,house_rows,offer_rows,summary,privacy_rows,privacy_receipts = [],[],[],[],[],[],[],[]
    for label,plan in scenarios():
        physical=plan["mode"]=="physical"
        enrolled=plan["owners"]
        offers=[]
        for supplier in (1,2):
            # Match the synthetic enrollment of the original paid bare application.
            parent_offer=parent_offers.get(("five_second_compact",str(supplier)),{})
            parent_owner=parent_offer.get("owner",str(supplier))
            vendor = "a" if supplier==1 or plan.get("same_owner") else "b"
            collected,ambiguity,homes = [],[],[]
            for holder in range(1,enrolled+1):
                key=("five_second_compact",str(supplier),f"{supplier}-{holder}")
                matching=parent_homes.get(key,{})
                upstream=(matching.get("paid_home_qualifies_5s")=="True" and matching.get("paid_occupied_unrelated")=="True"
                          and parent_offer.get("qualifies_5s")=="True" and not plan.get("no_parent")
                          and not (plan.get("different_home") and holder==7 and supplier==2))
                have_parent=upstream if physical else True
                recall=list(recall_rows(label,plan,supplier,holder,have_parent))
                tryout=list(advice_rows(label,plan,supplier,holder))
                incomplete=list(ambiguous_rows(label,plan,supplier,holder))
                if label in {"paired_persona_high","device_local_selector"} or holder in (1,7):
                    originals.extend(tryout)
                    ambig.extend(incomplete)
                    recall_records.extend(recall)
                collected.extend(tryout)
                ambiguity.extend(incomplete)
                approved=sum(r["explicit_approval_before_actuation"] for r in tryout)
                physically_applied=sum(r["physically_verified_exact"] and have_parent for r in tryout)
                linked=sum(r["physically_verified_exact"] and r["correct_top_choice"] and have_parent for r in tryout)
                yes=recall_gate(recall,"complete_and_accurate_physical" if physical else "complete_correct_digital_definition")
                custody_records,custody_gate=custody(label,plan,supplier,holder,yes)
                if custody_gate:
                    if label=="paired_persona_high" or holder in (1,7):
                        privacy_receipts.extend(custody_records)
                    privacy_rows.append(custody_gate)
                row={"case":label,"supplier":supplier,"holder":holder,"mode":plan["mode"],"individually_matched_original_e020_home":physical and upstream,
                     "original_look_recall_gate":yes,"original_valid_advice":len(tryout),"count_top_choice":sum(r["correct_top_choice"] for r in tryout),
                     "original_explicit_approvals":approved,"verified_approved_physical":physically_applied,
                     "correct_advice_and_verified_placement_same_event":linked,"unapproved_or_wrong_binding":sum(r["unapproved_actuation_or_stale_binding"] for r in tryout),
                     "linked_home_gate":physical and len(tryout)==24 and approved>=20 and physically_applied>=18 and linked>=18
                                        and not any(r["unapproved_actuation_or_stale_binding"] for r in tryout),
                     "strict_holder_custody":bool(custody_gate and custody_gate["holder_custody_gate"])}
                homes.append(row)
                house_rows.append(row)
            advice=contrast_summary(collected,ambiguity)
            site_gate=enrolled>=(10 if physical else 60)
            all_recall=site_gate and all(h["original_look_recall_gate"] for h in homes)
            all_linked=site_gate and all(h["linked_home_gate"] for h in homes)
            gate={"case":label,"supplier":supplier,"operating_owner":parent_owner if physical else vendor,"mode":plan["mode"],
                  "original_enrolled":enrolled,**advice,"original_recall_gate":all_recall,"paired_advice_and_physical_gate":all_recall and all_linked and advice["recommendation_gate"],
                  "holder_control_gate":site_gate and all(h["strict_holder_custody"] for h in homes)}
            offers.append(gate)
            offer_rows.append(gate)

        def independently_released(key):
            return len({r["operating_owner"] for r in offers if r[key]})>=2
        all_recall=independently_released("original_recall_gate")
        combined=independently_released("paired_advice_and_physical_gate")
        holder_control=independently_released("holder_control_gate")
        digital=not physical and len({r["operating_owner"] for r in offers if r["recommendation_gate"] and r["original_recall_gate"]})>=2
        summary.append({"case":label,"digital_paid_advice_and_saved_definitions":digital,"paid_physical_saved_recall":physical and all_recall,
                        "paired_physical_persona":physical and combined,"paired_strict_holder":physical and combined and holder_control,
                        "independently_audited_holder_controls_alone":holder_control,
                        "ordered_local_preset_if_advice_fails":physical and all_recall and not combined and not plan.get("act_from_advice",False) and not plan.get("stale_override",False)})
    return {"advice_originals":originals,"ambiguous_originals":ambig,"recall_originals":recall_records,"home_gates":house_rows,
            "offer_gates":offer_rows,"qualification":summary,"custody_gates":privacy_rows,"custody_originals":privacy_receipts}
