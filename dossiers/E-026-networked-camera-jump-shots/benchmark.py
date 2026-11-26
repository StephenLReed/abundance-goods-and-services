"""Replay matched camera arms and independently scored original shot outcomes."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import ceil
from random import Random
from statistics import fmean, median

COURTS = ("familiar", "held_out")
ARMS = ("onboard", "static", "static_replay", "ordinary_live", "dedicated", "late_keep", "late_drop")
POSITIONS = ("mid_left", "mid_top", "mid_right", "three_left_corner", "three_top", "three_right_arc")
BLOCKS = 12
REPS = 8
DRAWS = 3200
ALPHA_PER_CLAIM = .05 / 12
DECISION_MARGIN_MS = 25
EXPECTED_RELEASE_MS = 2600
LATE_START_MS = EXPECTED_RELEASE_MS - 200
EARLY_EXTENT_MS = 2160


def fixtures():
    ordinary = {"base": .59, "static": .034, "replay": .052, "live": .077, "dedicated": .117, "late": .095}
    yield "all_gates", ordinary
    yield "ordinary_is_only_mapping_and_replay", {**ordinary, "live": 0, "late": 0}
    yield "pools_well_held_out_fails", {**ordinary, "heldout_effect_loss": .145}
    yield "positive_smaller_than_five_points", {**ordinary, "static": 0, "replay": 0, "live": .030, "late": .02, "match_small_draw":True}
    crossing={**ordinary, "base": .413, "live": .218, "parent_case":"recreational_only"}
    yield "same_hardware_crossing", crossing
    yield "crossing_audit_with_no_other_onboard_win", {**crossing, "national_coverage": True}
    yield "crossing_with_other_winning_onboard_robot", {**crossing, "national_coverage": True, "other_onboard": True}
    yield "unresolved_onboard_comparison", {**ordinary, "base": .53}
    yield "already_beats_trained", {**ordinary, "base": .70, "parent_case":"trained"}
    yield "dedicated_only", {**ordinary, "static": .008, "replay": .013, "live": .007}
    yield "replay_only_ordinary_unusable", {**ordinary, "live": 0, "late": 0, "ordinary_camera_lost": True}
    yield "insufficient_original_attempts", {**ordinary, "short_panel": True}
    yield "same_unit_new_serial", {**ordinary, "wrong_unit": True}
    yield "reaimed_camera_with_ordinary_label", {**ordinary, "moved_ordinary_camera": True}
    yield "new_motion_marker_with_ordinary_label", {**ordinary, "new_ball_marker": True}
    yield "no_continuing_venue_privilege", {**ordinary, "absent_permission": True}
    yield "onboard_uses_external_static_map", {**ordinary, "contaminated_baseline": True}
    yield "heldout_map_available_before_disclosure", {**ordinary, "premapped_heldout": True}
    yield "different_live_compute_budget", {**ordinary, "unbalanced_budget": True}
    yield "arm_cache_carries_other_arm_replay", {**ordinary, "shared_cache": True}
    yield "scorer_reaches_policy", {**ordinary, "scorer_leak": True}
    yield "auto_postrelease_age_claim", {**ordinary, "late_stale": True}
    yield "dropped_arm_receives_final_window", {**ordinary, "late_control_leak": True}
    yield "parent_e025_protocol_unresolved", {**ordinary, "no_parent": True}


def assigned_arm_records(name, params, parent_case, candidate_serial):
    for arm in ARMS:
        parent_ok = not params.get("no_parent")
        normal_existing = arm != "dedicated" and arm != "onboard"
        existing_before = normal_existing and not params.get("moved_ordinary_camera")
        yield {"case": name, "arm": arm, "candidate_e025_case":parent_case,"candidate_e025_serial":candidate_serial,
               "arm_installed_serial": "substitute-02" if params.get("wrong_unit") and arm == "ordinary_live" else candidate_serial,
               "parent_protocol_in_scope": parent_ok, "existing_normal_venue_camera": existing_before,
               "uses_new_ball_marker":bool(params.get("new_ball_marker")) and arm=="ordinary_live",
               "uses_camera_derived_map": arm != "onboard" or bool(params.get("contaminated_baseline")),
               "map_after_heldout_disclosure": not (params.get("premapped_heldout") and arm=="static"),
               "uses_prior_completed_attempt_replay": arm not in ("onboard", "static"),
               "trial_process_state": f"{name}-replay-shared" if params.get("shared_cache") else f"{name}-{arm}",
               "common_initial_model": "baseline-before-disclosure",
               "independent_scoring_outside_policy": not params.get("scorer_leak"),
               "allocation_order_preregistered": True,
               "same_orientation_update_and_compute_budget":not (params.get("unbalanced_budget") and arm=="ordinary_live"),
               "ordinary_has_recurrent_venue_and_participant_scope": not params.get("absent_permission"),
               "main_input_configuration": "dedicated_tracking" if arm == "dedicated" else "original_onboard_and_scoped_venue",
               "late_assigned_drop": arm == "late_drop"}


def steps(arm, court, actual, params, rng):
    """Evaluate allowed synthetic observations under capture and local-ingress clocks."""
    if arm not in ("ordinary_live", "dedicated", "late_keep", "late_drop"):
        return [], False, False
    fast = arm == "dedicated"
    permitted = not (params.get("absent_permission") and court == "held_out" and not fast)
    gap = 10 if fast else 40
    early = EARLY_EXTENT_MS + rng.randrange(gap)
    offset = rng.randrange(gap)
    selected = [(early, False)] + [(t, True) for t in range(LATE_START_MS + offset, EXPECTED_RELEASE_MS, gap)]
    records = []
    for capture, late in selected:
        withheld = arm == "late_drop" and late and not params.get("late_control_leak")
        unavailable = not permitted or withheld or (params.get("ordinary_camera_lost") and not fast) or rng.random() < (.025 if fast else .105)
        synchronized = rng.random() >= (.006 if fast else .022)
        if fast:
            age = round(13 + rng.expovariate(1 / 6), 2)
            calibration = round(5.5 + rng.expovariate(1 / 3.5), 3)
            reference_error = round(8 + rng.expovariate(1 / 7), 3)
        else:
            age = round(31 + rng.expovariate(1 / 21) + (55 if rng.random() < .09 else 0), 2)
            calibration = round(17 + rng.expovariate(1 / 10), 3)
            reference_error = round(20 + rng.expovariate(1 / 22), 3)
        if late and params.get("late_stale") and not fast:
            age += 430
        delivered = not unavailable
        arrival = round(capture + age, 2) if delivered else None
        before_release = delivered and actual is not None and arrival < actual
        residual_within_envelope = calibration <= (27 if fast else 55) and reference_error <= (55 if fast else 90)
        max_age=120 if late else 160
        usable = (before_release and actual <= 4000 and age <= max_age and arrival + DECISION_MARGIN_MS <= actual
                  and synchronized and residual_within_envelope)
        records.append({"scheduled_late_window":late,"expected_release_ms":EXPECTED_RELEASE_MS,"actual_release_ms":actual,
                        "capture_ms":capture if delivered else None,"available_to_policy_ms":arrival,
                        "age_ms":age if delivered else None,"permitted_capture":permitted,"withheld_by_assignment":withheld,
                        "delivered":delivered,"trusted_time":delivered and synchronized,"separately_measured_calibration_residual_mm":calibration if delivered else None,
                        "reference_position_error_mm":reference_error if delivered else None,"before_release":before_release,
                        "usable_by_policy_cutoff":usable})
    return records, any(r["usable_by_policy_cutoff"] for r in records if not r["scheduled_late_window"]), any(
        r["usable_by_policy_cutoff"] for r in records if r["scheduled_late_window"])


def outcome_rows(name, params):
    schedule_rng = Random(25650375)
    performance_rng = Random(5109)
    paired_rng = Random(8722)
    camera_rng = Random(97365)
    source_rows, timing_rows, timing_sample = [], [], []
    block_count = 8 if params.get("short_panel") else BLOCKS
    for court in COURTS:
        for block in range(block_count):
            block_effect=.019 * ((block * 7) % 5 - 2)
            for pos, position in enumerate(POSITIONS):
                for rep in range(REPS):
                    order = list(ARMS)
                    schedule_rng.shuffle(order)
                    paired_draw=paired_rng.random()
                    for offset, arm in enumerate(order):
                        rng=performance_rng
                        shared_feed_fault=court == "held_out" and block == 1 and pos == 2 and rep == 3
                        caught = not shared_feed_fault and rng.random() >= .013
                        release = round(EXPECTED_RELEASE_MS + rng.gauss(0, 72), 2) if caught else None
                        if caught and rng.random() < .008:
                            release = 4160
                        jumping = caught and rng.random() >= .008
                        landed = jumping and rng.random() >= .011
                        controlled = landed and release <= 4000
                        frames, early, late = steps(arm, court, release, params, camera_rng)
                        identifier=f"{court}-{block+1}-{position}-{rep+1}-{arm}"
                        for f in frames:
                            stamped = {"case": name, "original": identifier, "arm": arm, "court": court, **f}
                            timing_rows.append(stamped)
                            if block in (0,1,2,3) and rep in (0,1) and pos in (0,4):
                                timing_sample.append(stamped)
                        prob=params["base"]+block_effect+(.039 if pos<3 else -.039)-(.006 if court == "held_out" else 0)
                        if arm not in ("onboard", "dedicated"):
                            prob+=params["static"]
                        if arm in ("static_replay","ordinary_live","late_keep","late_drop") and block>0:
                            prob+=params["replay"]
                        if arm=="ordinary_live" and (early or late):
                            delta=params["live"]
                            if court=="held_out":
                                delta-=params.get("heldout_effect_loss",0)
                            prob+=delta
                        if arm=="dedicated" and (early or late):
                            prob+=params["dedicated"]
                        if arm in ("late_keep","late_drop"):
                            # Both late sub-arms have identical map, replay and early feed.
                            if early:
                                prob+=.013
                            if late:
                                prob+=params["late"]
                        draw=paired_draw if params.get("match_small_draw") else rng.random()
                        raw=release is not None and draw < prob
                        source_rows.append({"case":name,"original":identifier,"court":court,"block":block+1,"position":position,
                                            "weight_class":"mid" if pos<3 else "three","matched_cell_slot":rep+1,"randomized_order_in_slot":offset+1,
                                            "arm":arm,"original_feed_validated":not shared_feed_fault,"caught":caught,
                                            "expected_release_ms":EXPECTED_RELEASE_MS,"actual_release_ms":release,"feet_airborne":jumping,
                                            "landed_with_no_intervention":landed,"valid_original_execution":controlled,
                                            "raw_make":raw,"practical_make":raw and controlled,"usable_early_observation":early,
                                            "usable_final_scheduled_200ms_observation":late,
                                            "retained_fallback":arm in ("ordinary_live","dedicated","late_keep","late_drop") and not (early or late)})
    return source_rows, timing_rows, timing_sample


def quantile(values, percentile):
    if not values:
        return None
    ordered=sorted(values)
    return ordered[max(0,ceil(percentile*len(ordered))-1)]


def timing_diagnostics(case, rows, originals):
    for arm in ("ordinary_live","dedicated","late_keep","late_drop"):
        for court in COURTS:
            shots=[r for r in originals if (r["arm"],r["court"])==(arm,court)]
            events=[r for r in rows if (r["arm"],r["court"])==(arm,court)]
            allowed=[r for r in events if r["permitted_capture"] and not r["withheld_by_assignment"]]
            sent=[r for r in allowed if r["delivered"]]
            ages=[r["age_ms"] for r in sent]
            late_rows=[r for r in sent if r["scheduled_late_window"]]
            yield {"case":case,"arm":arm,"court":court,"original_attempts":len(shots),
                   "planned_candidate_samples":len(events),"permitted_not_withheld":len(allowed),
                   "received_original_candidates":len(sent),"unavailable_when_allowed":len(allowed)-len(sent),
                   "late_scheduled_candidates_arriving_after_actual_release":sum(not r["before_release"] and r["actual_release_ms"] is not None for r in late_rows),
                   "late_scheduled_candidates_with_untrusted_time":sum(not r["trusted_time"] for r in late_rows),
                   "attempts_with_usable_early_observation":sum(r["usable_early_observation"] for r in shots),
                   "attempts_with_usable_final_observation":sum(r["usable_final_scheduled_200ms_observation"] for r in shots),
                   "p50_capture_policy_ms":quantile(ages,.5),"p95_capture_policy_ms":quantile(ages,.95),"p99_capture_policy_ms":quantile(ages,.99),
                   "p95_calibration_residual_mm":quantile([r["separately_measured_calibration_residual_mm"] for r in sent],.95),
                   "p95_reference_position_error_mm":quantile([r["reference_position_error_mm"] for r in sent],.95)}


def court_rates(rows):
    cells=defaultdict(list)
    for r in rows:
        cells[r["arm"],r["court"],r["block"]].append(r["practical_make"])
    return {(arm,court):tuple(fmean(values) for (a,c,_), values in sorted(cells.items()) if (a,c)==(arm,court))
            for arm in ARMS for court in COURTS}


def feed_contrasts(case, scores):
    variants=[("ordinary_pooled","ordinary_live","onboard",COURTS),
              ("ordinary_heldout","ordinary_live","onboard",("held_out",)),("static_map","static","onboard",COURTS),
              ("map_and_replay","static_replay","onboard",COURTS),("dedicated","dedicated","onboard",COURTS),
              ("late_keep_minus_drop","late_keep","late_drop",COURTS)]
    rng=Random(4389045)
    for label,treatment,control,courts in variants:
        series=[[a-b for a,b in zip(scores[treatment,court],scores[control,court])] for court in courts]
        point=fmean(fmean(x) for x in series)
        model=[fmean(fmean(rng.choices(x,k=len(x))) for x in series) for _ in range(DRAWS)]
        lb=quantile(model,ALPHA_PER_CLAIM)
        # A nominally positive difference still needs the preregistered point-size gate.
        yield {"case":case,"contrast":label,"treated_arm":treatment,"control_arm":control,"courts":"|".join(courts),
               "candidate_blocks":sum(map(len,series)),"point_pp":round(100*point,6),"one_sided_joint_lower_pp":round(100*lb,6),
               "point_at_least_five":point>=.05,"lower_above_zero":lb>0,"lower_at_least_five":lb>=.05}


def e025_people(rows, distribution):
    """Measure the independently recruited parent cohort on its original court blocks."""
    grouped=defaultdict(list)
    for r in rows:
        if r["case"]=="trained" and r["group"] in ("recreational","trained"):
            grouped[r["unit"],r["court"],int(r["day"])].append(r["practical_make"]=="True")
    people={c:[[r["id"] for r in distribution if r["cohort"]==c and r["weight_group"]==g] for g in ("women","men")]
            for c in ("recreational","trained")}
    rates={(u,c):tuple(fmean(grouped[u,c,d]) for d in range(1,7)) for groups in people.values() for group in groups for u in group for c in COURTS}
    return people,rates


def human_contrasts(case, scores, people, rates):
    @lru_cache(maxsize=None)
    def one_court(person,court,days):
        return fmean(rates[person,court][d] for d in days)

    def compare(position,camera_blocks,original_blocks,subjects):
        measured=fmean(fmean(scores[position,c][d] for d in camera_blocks[i]) for i,c in enumerate(COURTS))
        mids=median(fmean(one_court(u,c,original_blocks[i]) for i,c in enumerate(COURTS)) for u in subjects)
        return measured,mids

    rng=Random(15849)
    originals=tuple(tuple(range(6)) for _ in COURTS)
    total=len(scores["onboard","familiar"])
    original_robot=tuple(tuple(range(total)) for _ in COURTS)
    for cohort,groups in people.items():
        actual=[u for group in groups for u in group]
        modes=("onboard","ordinary_live")
        differences={m:[] for m in modes}
        for _ in range(DRAWS):
            camera_blocks=tuple(tuple(rng.choices(range(total),k=total)) for _ in COURTS)
            original_blocks=tuple(tuple(sorted(rng.choices(range(6),k=6))) for _ in COURTS)
            subjects=[u for group in groups for u in rng.choices(group,k=len(group))]
            for m in modes:
                robot,human=compare(m,camera_blocks,original_blocks,subjects)
                differences[m].append(robot-human)
        for m in modes:
            robot,human=compare(m,original_robot,originals,actual)
            lower=quantile(differences[m],ALPHA_PER_CLAIM)
            upper=quantile(differences[m],1-ALPHA_PER_CLAIM)
            yield {"case":case,"robot_arm":m,"human_cohort":cohort,"original_robot_score":round(robot,6),"original_e025_human_median":round(human,6),
                   "point_difference_pp":round(100*(robot-human),6),"simultaneous_lower_pp":round(100*lower,6),"simultaneous_upper_pp":round(100*upper,6),
                   "proved_superior":lower>0,"upper_at_or_below_zero":upper<=0}


def qualify_case(name, params, attempts, trace, arms, parent_gate, people, rates):
    sizes=Counter(r["arm"] for r in attempts)
    cells=Counter((r["arm"],r["court"],r["block"],r["position"]) for r in attempts)
    parent_ok=(parent_gate["matched_protocol_valid"]=="True" and parent_gate["sequence_gate_for_claim"]=="True"
               and parent_gate["architecture"]=="jump")
    preconditions=(parent_ok and all(r["parent_protocol_in_scope"] and r["same_orientation_update_and_compute_budget"]
                                    and r["map_after_heldout_disclosure"] and r["independent_scoring_outside_policy"]
                                    and r["allocation_order_preregistered"] for r in arms)
                   and len({r["trial_process_state"] for r in arms})==len(ARMS)
                   and len({r["common_initial_model"] for r in arms})==1
                   and {r["arm_installed_serial"] for r in arms}=={arms[0]["candidate_e025_serial"]}
                   and not arms[0]["uses_camera_derived_map"] and len({r["original"] for r in attempts})==len(attempts)
                   and min(sizes.values())>=960 and len({(r["court"],r["block"]) for r in attempts})>=6
                   and len(cells)==len(ARMS)*len(COURTS)*BLOCKS*len(POSITIONS) and set(cells.values())=={REPS})
    existing={r["arm"]:preconditions and r["existing_normal_venue_camera"]
              and r["ordinary_has_recurrent_venue_and_participant_scope"] and not r["uses_new_ball_marker"] for r in arms}
    usable_ordinary_blocks={c:{r["block"] for r in attempts if (r["arm"],r["court"])==("ordinary_live",c) and
                               (r["usable_early_observation"] or r["usable_final_scheduled_200ms_observation"])} for c in COURTS}
    ordinary=existing["ordinary_live"] and all(len(b)>=6 for b in usable_ordinary_blocks.values())
    scores=court_rates(attempts)
    effects=list(feed_contrasts(name,scores))
    deltas={r["contrast"]:r for r in effects}
    gain={k:r["point_at_least_five"] and r["lower_above_zero"] for k,r in deltas.items()}
    ordinary_gain=ordinary and gain["ordinary_pooled"]
    an_actual_late_feed=any(r["scheduled_late_window"] and r["usable_by_policy_cutoff"] and r["arm"]=="late_keep" for r in trace)
    late_comparison_clean=not any(r["scheduled_late_window"] and r["delivered"] and r["arm"]=="late_drop" for r in trace)
    human=list(human_contrasts(name,scores,people,rates)) if ordinary_gain else []
    on=[r for r in human if r["robot_arm"]=="onboard"]
    with_feed=[r for r in human if r["robot_arm"]=="ordinary_live"]
    onboard_wins=bool(on) and all(r["proved_superior"] for r in on)
    ordinary_wins=bool(with_feed) and all(r["proved_superior"] for r in with_feed)
    beyond_onboard=bool(on) and any(r["upper_at_or_below_zero"] for r in on)
    crossing=ordinary_gain and ordinary_wins and beyond_onboard
    verified_national=(bool(params.get("national_coverage")) and not params.get("other_onboard")
                       and parent_gate["trained_nested"]!="True")
    return {"case":name,"same_e025_and_comparison_scope":preconditions,"minimum_original_attempts_per_arm":min(sizes.values()),
            "ordinary_scope_and_permissions":existing["ordinary_live"],"ordinary_at_least_six_observed_live_blocks_per_court":ordinary,
            "ordinary_at_least_five_positive":ordinary_gain,
            "ordinary_five_lower":ordinary_gain and deltas["ordinary_pooled"]["lower_at_least_five"],
            "ordinary_joint_heldout":ordinary_gain and gain["ordinary_heldout"],
            "qualified_final_window_beside_early_map_replay":ordinary_gain and existing["late_keep"] and existing["late_drop"]
                                                            and gain["late_keep_minus_drop"] and an_actual_late_feed and late_comparison_clean,
            "has_actual_usable_assigned_late_observations":an_actual_late_feed,"late_dropout_control_clean":late_comparison_clean,
            "static_map_improves":existing["static"] and gain["static_map"],
            "static_plus_delayed_improves":existing["static_replay"] and gain["map_and_replay"],
            "dedicated_improves":preconditions and gain["dedicated"],
            "ordered_dedicated_alternative":preconditions and gain["dedicated"] and not ordinary_gain,
            "ordered_map_and_replay_alternative":existing["static_replay"] and gain["map_and_replay"] and not ordinary_gain,
            "same_robot_benefits_and_onboard_already_wins":ordinary_gain and onboard_wins,
            "same_robot_feeds_cross_existing_human_medians":crossing,
            "feed_wins_onboard_interval_unresolved":ordinary_gain and ordinary_wins and not (onboard_wins or beyond_onboard),
            "parent_already_has_onboard_trained_win":parent_gate["trained_nested"]=="True",
            "adequately_audited_no_other_onboard_winner":verified_national,
            "national_rescue_with_coverage":crossing and verified_national},effects,human


def replay(parent_gates, rows, distribution):
    people,rates=e025_people(rows,distribution)
    candidate_serial,={r["unit"] for r in rows if r["case"]=="trained" and r["group"]=="candidate"}
    decisions,contrasts,human,eligible,attempts,frame_samples,timing=[],[],[],[],[],[],[]
    for name,params in fixtures():
        parent_case=params.get("parent_case","small_unresolved_margin")
        arm=list(assigned_arm_records(name,params,parent_case,candidate_serial))
        all_attempts,measurements,sample=outcome_rows(name,params)
        decision,effects,panels=qualify_case(name,params,all_attempts,measurements,arm,parent_gates[parent_case],people,rates)
        decisions.append(decision)
        contrasts.extend(effects)
        human.extend(panels)
        eligible.extend(arm)
        if name in ("all_gates","auto_postrelease_age_claim","no_continuing_venue_privilege","dropped_arm_receives_final_window"):
            frame_samples.extend(sample)
        if name=="all_gates":
            attempts.extend(all_attempts)
        timing.extend(timing_diagnostics(name,measurements,all_attempts))
    return {"qualification":decisions,"feed_contrasts":contrasts,"human_contrasts":human,"arm_scope":eligible,
            "originals":attempts,"frame_examples":frame_samples,"timing":timing}
