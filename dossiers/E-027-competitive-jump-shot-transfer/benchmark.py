"""Synthetic retained-possession replay for the E-027 transfer tests."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import ceil
from random import Random
from statistics import fmean, median

STAGES = ("moving", "guarded", "late_clock", "scrimmage", "elite_guarded", "novel_guarded")
PARENT_COURTS = ("familiar", "held_out")
POS = ("mid_left", "mid_top", "mid_right", "three_left_corner", "three_top", "three_right_arc")
DRAW_COUNT = 2400
ALPHA = .05 / len(STAGES)
REPEATS = 8
DEFENDERS = tuple(f"defender-{i:02}" for i in range(1, 9))
CLUBS = {d:f"club-{i//2+1}" for i,d in enumerate(DEFENDERS)}
PRESSURE_STAGES = set(STAGES) - {"moving"}


def fixtures():
    yield "all_qualified", "elite_clear", {}, ()
    yield "moving_advantage_only", "trained", {"guarded":"low_productivity"}, ()
    yield "raw_release_beats_but_possession_loses", "trained", {"guarded":"conditional_only"}, ()
    yield "guarded_interval_not_decisive", "trained", {"guarded":"near_tie"}, ()
    yield "guarded_but_two_second_clock_fails", "trained", {"late_clock":"slow_release"}, ()
    yield "guarded_but_scrimmage_loses", "trained", {"scrimmage":"pass_and_turnover_tail"}, ()
    yield "elite_wins_without_parent_elite", "trained", {}, ()
    yield "nominal_defender_is_passive", "trained", {"guarded":"passive"}, ()
    yield "defenders_go_easier_on_robot", "trained", {"guarded":"unequal_pressure"}, ()
    yield "recorded_contact_breach", "trained", {"guarded":"contact"}, ()
    yield "entered_reserved_spacing_without_contact", "trained", {"guarded":"clearance"}, ()
    yield "signal_claimed_from_actual_catch", "trained", {"late_clock":"wrong_clock_origin"}, ()
    yield "scripted_scrimmage", "trained", {"scrimmage":"scripted"}, ()
    yield "scrimmage_without_site_approval", "trained", {"scrimmage":"venue_no_approval"}, ()
    yield "heldout_parent_court_relabelled_new", "trained", {"novel_guarded":"already_known"}, ()
    yield "missing_person_date_position", "trained", {"guarded":"missing_record"}, ()
    yield "untested_replacement_biped", "trained", {}, ("wrong_robot",)
    yield "external_venue_controller_active", "trained", {}, ("uses_external",)
    yield "parent_never_beat_trained", "recreational_only", {}, ()
    yield "incumbent_does_not_attend", "trained", {"guarded":"poor_incumbent_attendance"}, ()
    yield "apparatus_fault_retained", "trained", {"guarded":"shared_feed_fault"}, ()


def shape(stage):
    return (("novel_court",), 12) if stage=="novel_guarded" else (PARENT_COURTS, 6)


def variant_scope(mode):
    return {"external_referee_clock":mode!="wrong_clock_origin","independently_approved_site":mode!="venue_no_approval",
            "unscripted_if_scrimmage":mode!="scripted","previously_unseen_if_claimed":mode!="already_known"}


def original(stage,mode,cohort,unit,city,day,p,rep,number,rng,bias):
    robot=cohort=="robot"
    guarded=stage in PRESSURE_STAGES
    near=(rep+day+p+number)%2==0
    active_defender=guarded and not (robot and mode=="passive")
    defender=DEFENDERS[(rep//2+day*5+2*p+number//2)%len(DEFENDERS)] if guarded else ""
    side="left" if (rep//2+day+p+number//2)%2 else "right"
    separation=round(rng.uniform(1.54,1.96) if near else rng.uniform(2.54,3.46),3) if guarded else None
    speed=round(rng.uniform(.85,1.50),3) if active_defender else 0
    if robot and mode=="unequal_pressure":
        speed=round(speed*.48,3)
    pressure_time=round((separation-.90)/max(speed,.15),3) if guarded else None
    closest=round(rng.uniform(.93,1.31),3) if guarded else None
    absent_appointment=(3*number+5*day+(city=="held_out"))%11 in (0,3)
    present=not (mode=="poor_incumbent_attendance" and not robot and absent_appointment)
    apparatus_fault=mode=="shared_feed_fault" and city=="held_out" and day==3 and p==2
    movement_ready=(rng.random()<(.98 if robot else .99)) and present and not apparatus_fault
    pass_speed=round(3.0+((rep+day+p+number)%3)*.65,2)
    pass_height=("low_chest","middle_chest","high_chest")[(rep+day+p+number)%3]
    # Times measured from the independently scheduled possession cue.
    delivery=round(rng.uniform(.04,.22),4) if movement_ready else None
    caught=movement_ready and rng.random()<(.985 if robot else .978)
    catch=round(delivery+.31+.19*rng.random(),4) if caught else None
    action_limit=.961 if robot else .955
    if stage=="scrimmage":
        action_limit=.884 if robot else .87
    if robot and mode=="conditional_only":
        action_limit=.535
    if robot and mode=="pass_and_turnover_tail":
        action_limit=.60
    released=caught and rng.random()<action_limit
    release=round(catch+rng.uniform(.47,1.06),4) if released else None
    if release is not None and robot and mode in ("slow_release","wrong_clock_origin"):
        release=round(release+1.17,4)
    contact=mode=="contact" and robot and city=="familiar" and day==1 and p==2 and rep==0
    if contact:
        closest=0
    elif mode=="clearance" and robot and city=="familiar" and day==1 and p==2 and rep==0:
        closest=.69
    airborne=released and rng.random()<.986
    landed=airborne and rng.random()<.985 and not contact
    rules_ok=released and rng.random()>=.012
    clock=(release<=2 if stage=="late_clock" else release-delivery<=4) if released else False
    clock_from_receipt=(release-catch<=2) if released and stage=="late_clock" else False
    protected_space_clear=closest is None or closest>=.9
    legal=bool(present and movement_ready and caught and airborne and landed and rules_ok and clock and protected_space_clear)
    failure=next((label for ok,label in ((present,"absent"),(not apparatus_fault,"common_feeder_fault"),(movement_ready,"missed_route"),
          (caught,"failed_receipt"),(released,("pass_out","changed_role","turnover","timeout")[(rep+day+p)%4] if stage=="scrimmage" else "no_release"),
          (not contact,"contact_stop"),(protected_space_clear,"clearance_stop"),(clock,"late_release"),(airborne,"no_airborne_release"),
          (landed,"uncontrolled_landing"),(rules_ok,"foot_or_possession_violation")) if not ok),"")
    if robot:
        p_make={"moving":.765,"guarded":.741,"late_clock":.711,"scrimmage":.742,"elite_guarded":.831,"novel_guarded":.735}[stage]
        if mode=="low_productivity":
            p_make=.435
        elif mode=="conditional_only":
            p_make=.776
        elif mode=="near_tie":
            p_make=.566
    else:
        p_make={"moving":.622,"guarded":.550,"late_clock":.514,"scrimmage":.557,"elite_guarded":.642,"novel_guarded":.545}[stage]
    effective=p_make+bias+(.043 if p<3 else -.043)-(.025 if guarded and near else 0)+.012*((day+2*p)%4-1.5)
    raw=released and rng.random()<effective
    return {"stage":stage,"fixture":mode,"cohort":cohort,"unit":unit,"court":city,"day":day,
            "position":POS[p],"distance_band":"midrange" if p<3 else "three_point","slot":rep+1,
            "original_scheduled":True,"original_player_present":present,"contact_breach":contact,"movement_zone_reached":movement_ready,
            "original_defender":defender,"original_defender_club":CLUBS.get(defender,""),
            "feed_attendant":f"attendant-{(day+p)%3+1}","actively_closes_out":active_defender,
            "separation_stratum":("1.5_to_2.0" if near else "2.5_to_3.5") if guarded else "",
            "initial_separation_m":separation,"approach_side":side if guarded else "","mean_closing_speed_m_s":speed if guarded else "",
            "projected_pressure_window_s":pressure_time,"observed_min_player_distance_m":closest,
            "assigned_pass_speed_m_s":pass_speed,"assigned_pass_height_band":pass_height,"shared_apparatus_fault":apparatus_fault,
            "scheduled_cue_s":0,"actual_pass_start_s":delivery,"actual_possession_s":catch,"actual_release_s":release,
            "both_feet_airborne_at_release":airborne,"controlled_landing":landed,"passes_original_clock":clock,
            "would_pass_illegal_receipt_reset":clock_from_receipt,"legal_airborne_release_and_resolved_landing":legal,
            "raw_basket":raw,"practical_basket_per_original":raw and legal,"original_failure":failure}


def panel(stage,mode,subjects,candidate):
    court_names,days=shape(stage)
    roster="elite" if stage=="elite_guarded" else "trained"
    eligible=[s for s in subjects if s["cohort"]==roster]
    human_rng=Random(31055+STAGES.index(stage)*81)
    robot_rng=Random(88037+STAGES.index(stage)*81)
    people=[]
    for n,s in enumerate(eligible):
        b=human_rng.gauss(0,.055)
        for court in court_names:
            for day in range(1,days+1):
                for p in range(len(POS)):
                    people.append(original(stage,mode,roster,s["id"],court,day,p,0,n,human_rng,b))
    robot=[original(stage,mode,"robot",candidate,court,day,p,j,0,robot_rng,0)
           for court in court_names for day in range(1,days+1) for p in range(len(POS)) for j in range(REPEATS)]
    if mode=="missing_record":
        del robot[27]
    return robot,people,eligible


def summarize(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r["unit"],r["court"],r["day"]].append(r["practical_basket_per_original"])
    by_person=defaultdict(dict)
    for (u,c,d),values in groups.items():
        by_person[u][c,d]=fmean(values)
    return by_person


def pressure_scope(stage,mode,robot,human):
    if stage not in PRESSURE_STAGES:
        return []
    output=[]
    for label,low,high in (("1.5_to_2.0",1.5,2),("2.5_to_3.5",2.5,3.5)):
        rr=[r for r in robot if r["separation_stratum"]==label]
        hh=[r for r in human if r["separation_stratum"]==label]
        means=[fmean(r["mean_closing_speed_m_s"] for r in rows) for rows in (rr,hh)]
        time=[fmean(r["projected_pressure_window_s"] for r in rows) for rows in (rr,hh)]
        defender_shares=[Counter(r["original_defender"] for r in rows) for rows in (rr,hh)]
        defender_gap=max(abs(defender_shares[0][d]/len(rr)-defender_shares[1][d]/len(hh)) for d in DEFENDERS)
        side_gap=abs(fmean(r["approach_side"]=="left" for r in rr)-fmean(r["approach_side"]=="left" for r in hh))
        active=min(fmean(r["actively_closes_out"] for r in group) for group in (rr,hh))
        geometry=all(low<=r["initial_separation_m"]<=high for r in rr+hh)
        safe=not any(r["contact_breach"] for r in rr+hh)
        clearance=all(r["observed_min_player_distance_m"]>=.9 for r in rr+hh)
        passes=(active>=.90 and geometry and max(means)-min(means)<=.12 and abs(time[0]-time[1])<=.17
                and defender_gap<=.10 and side_gap<=.10 and safe and clearance)
        output.append({"stage":stage,"fixture":mode,"stratum":label,"candidate_originals":len(rr),"human_originals":len(hh),
                       "robot_mean_closing_m_s":round(means[0],6),"human_mean_closing_m_s":round(means[1],6),
                       "robot_pressure_window_s":round(time[0],6),"human_pressure_window_s":round(time[1],6),
                       "lowest_live_effort_rate":round(active,6),"max_defender_assignment_share_difference":round(defender_gap,6),
                       "side_share_difference":round(side_gap,6),"start_geometry_pass":geometry,"no_contact_breach":safe,
                       "independently_observed_configured_clearance":clearance,
                       "matched_active_defense_gate":passes})
    return output


def group_intervals(stage,robot,human,enrollment):
    courts,days=shape(stage)
    blocks=tuple(tuple(range(1,days+1)) for _ in courts)
    scorers=summarize(robot+human)
    r=robot[0]["unit"]
    groups=[[s["id"] for s in enrollment if s["weight_group"]==g] for g in ("women","men")]
    participants=[i for g in groups for i in g]

    @lru_cache(maxsize=None)
    def weighted(u,c,indices):
        return fmean(scorers[u][c,d] for d in indices)

    def panel_score(shooter,sets):
        return fmean(weighted(shooter,c,sets[i]) for i,c in enumerate(courts))

    observed_r=panel_score(r,blocks)
    observed_h=median(panel_score(u,blocks) for u in participants)
    # Pair the same scheduled court-day resample for both groups. Inside
    # people keep each preregistered enrollment stratum independently sampled.
    rng=Random(28400+STAGES.index(stage))
    values=[]
    for _ in range(DRAW_COUNT):
        sample=tuple(tuple(sorted(rng.choices(original,k=len(original)))) for original in blocks)
        chosen=[u for stratum in groups for u in rng.choices(stratum,k=len(stratum))]
        values.append(panel_score(r,sample)-median(panel_score(u,sample) for u in chosen))
    values.sort()
    def quantile(p):
        return values[ceil(p*len(values))-1]

    defender_risk,club_risk=[],[]
    if stage in PRESSURE_STAGES:
        for key,group,storage in (("original_defender",DEFENDERS,defender_risk),
                                  ("original_defender_club",sorted(set(CLUBS.values())),club_risk)):
            for member in group:
                r_rows=summarize([a for a in robot if a[key]!=member])[r]
                h_rows=summarize([a for a in human if a[key]!=member])
                score_r=fmean(fmean(r_rows[c,k] for k in slots if (c,k) in r_rows) for c,slots in zip(courts,blocks))
                score_h=median(fmean(fmean(h_rows[u][c,k] for k in slots if (c,k) in h_rows[u]) for c,slots in zip(courts,blocks))
                               for u in participants)
                storage.append(score_r-score_h)
    return {"candidate_practical":round(observed_r,6),"human_cohort_median_practical":round(observed_h,6),
            "gain_pp":round(100*(observed_r-observed_h),6),"joint_one_sided_lower_pp":round(100*quantile(ALPHA),6),
            "two_sided_lower_pp":round(100*quantile(.025),6),"two_sided_upper_pp":round(100*quantile(.975),6),
            "min_drop_defender_difference_pp":round(100*min(defender_risk),6) if defender_risk else "",
            "min_drop_defender_club_difference_pp":round(100*min(club_risk),6) if club_risk else "",
            "point_result_stable_dropping_any_defender":not defender_risk or min(defender_risk+club_risk)>0,
            "supported_positive_gain":quantile(ALPHA)>0}


def safe_ratio(part,whole):
    return round(part/whole,6) if whole else None


def pool_incumbent(trials):
    blocks=defaultdict(list)
    appointments=defaultdict(list)
    for r in trials:
        blocks[r["court"],r["day"]].append(r["practical_basket_per_original"])
        appointments[r["unit"],r["court"],r["day"]].append(r["original_player_present"])
    appearance=fmean(any(states) for states in appointments.values())
    scores=[fmean(row) for row in blocks.values()]
    rng=Random(825141)
    values=sorted(fmean(rng.choices(scores,k=len(scores))) for _ in range(DRAW_COUNT))
    return {"incumbent_original_appointments":len(appointments),"incumbent_original_possessions":len(trials),
            "incumbent_appearance_share":round(appearance,6),
            "incumbent_mean_original_score":round(fmean(scores),6),"incumbent_one_sided_lower95":round(values[ceil(.05*len(values))-1],6),
            "incumbent_available":appearance>=.9 and values[ceil(.05*len(values))-1]>=.25}


def stage_measurement(stage,mode,subjects,serial):
    robot,human,people=panel(stage,mode,subjects,serial)
    per_person=Counter(r["unit"] for r in human)
    shapes=Counter((r["court"],r["day"],r["position"]) for r in robot)
    combined=robot+human
    ids={(r["unit"],r["court"],r["day"],r["position"],r["slot"]) for r in combined}
    courts,days=shape(stage)
    expected=len(courts)*days*len(POS)
    sampling=(len(robot)>=480 and len(shapes)==expected and set(shapes.values())=={REPEATS} and len(ids)==len(combined)
              and len(people)>=24 and all(n>=12 for n in Counter(s["weight_group"] for s in people).values())
              and len({s["independent_site"] for s in people})>=3
              and min(per_person.values())>=60 and set(per_person.values())=={expected})
    observed=pressure_scope(stage,mode,robot,human)
    scope=variant_scope(mode)
    included=sampling and all(row["matched_active_defense_gate"] for row in observed) and all(scope.values())
    ci=group_intervals(stage,robot,human,people) if included else None
    tally=Counter(r["original_failure"] for r in robot if r["original_failure"])
    base={"stage":stage,"fixture":mode,"fixed_candidate_serial":serial,"number_original_robot":len(robot),
          "independent_sessions":len({(r["court"],r["day"]) for r in robot}),"candidate_courts":"|".join(courts),
          "number_original_human":len(human),"human_people":len(people),"min_originals_per_person":min(per_person.values()),
          "original_panel_presence_and_balance":sampling,**scope,
          "candidate_valid_legal_releases":sum(r["legal_airborne_release_and_resolved_landing"] for r in robot),
          "candidate_practical_baskets":sum(r["practical_basket_per_original"] for r in robot),
          "candidate_raw_baskets":sum(r["raw_basket"] for r in robot),
          "candidate_conditional_make_rate":safe_ratio(sum(r["practical_basket_per_original"] for r in robot),sum(r["legal_airborne_release_and_resolved_landing"] for r in robot)),
          "human_conditional_make_rate":safe_ratio(sum(r["practical_basket_per_original"] for r in human),sum(r["legal_airborne_release_and_resolved_landing"] for r in human)),
          "clock_fault_count":tally["late_release"],"passout_or_role_change_count":tally["pass_out"]+tally["changed_role"],
          "original_nonrelease_and_turnovers_count":tally["no_release"]+tally["turnover"],"timeout_count":tally["timeout"],
          "failed_moving_route_or_receipt":tally["missed_route"]+tally["failed_receipt"],"sample_quality_for_comparison":included,
          "scope_condition_pass":bool(ci and ci["supported_positive_gain"] and ci["point_result_stable_dropping_any_defender"])}
    return base,ci,observed,robot,human


def determine(case,parent,flags,stages,interval,inc,serial):
    legal_parent=parent["matched_protocol_valid"]=="True" and parent["trained_nested"]=="True" and parent["no_external_control"]=="True"
    same_serial=all(row["fixed_candidate_serial"]==serial for row in stages.values())
    original_unit=legal_parent and same_serial and "uses_external" not in flags
    checks={s:r["scope_condition_pass"] for s,r in stages.items()}
    move=original_unit and checks["moving"]
    guard=move and checks["guarded"]
    elite=guard and parent["elite_nested"]=="True" and checks["elite_guarded"]
    incumbent=inc["incumbent_available"]
    match="not_resolved"
    if original_unit and interval:
        lo,hi=interval["two_sided_lower_pp"],interval["two_sided_upper_pp"]
        if -5<=lo<=hi<=5:
            match="equivalent_within_five_points"
        elif hi<0:
            match="trained_human_higher"
        elif lo>0:
            match="robot_higher"
        else:
            match="indeterminate"
    return {"case":case,"initial_e025_trained_and_rec":legal_parent,"parent_elite":parent["elite_nested"]=="True",
            "prior_serial":serial,"tested_serial":stages["guarded"]["fixed_candidate_serial"],"onboard_only":"uses_external" not in flags,
            "same_qualified_locally_controlled_device":original_unit,"moving_open":move,"live_no_contact_guarded":guard,
            "guarded_and_two_second":guard and checks["late_clock"],"approved_scrimmage_nested":guard and checks["scrimmage"],
            "same_robot_open_and_guarded_elite":elite,"novel_guarded_beyond_both_original_courts":guard and checks["novel_guarded"],
            "trained_incumbent_available":incumbent,"ordered_incumbent_when_valid_robot_comparison_falls_short":
            incumbent and original_unit and not guard and match=="trained_human_higher","directional_guarded_comparison":match}


def replay(parent,people,originals,camera_gate):
    serial,={r["unit"] for r in originals if r["case"]=="trained" and r["group"]=="candidate"}
    @lru_cache(maxsize=None)
    def stage(stage_id,mode,serial_in_court):
        return stage_measurement(stage_id,mode,people,serial_in_court)

    results,stages,intervals,pressure,incumbents,attempts=[],[],[],[],[],[]
    for name,initial,variants,flags in fixtures():
        ratings={}
        actual_serial="replacement-serial-02" if "wrong_robot" in flags else serial
        for s in STAGES:
            mode=variants.get(s,"normal")
            record,ci,closed,robot,human=stage(s,mode,actual_serial)
            ratings[s]=record
            stages.append({"case":name,**record})
            if ci:
                intervals.append({"case":name,"stage":s,**ci})
            pressure.extend({"case":name,**r} for r in closed)
            if name=="all_qualified":
                attempts.extend({"case":name,**r} for r in robot)
                if s=="guarded":
                    attempts.extend({"case":name,**r} for r in human)
            elif name=="apparatus_fault_retained" and s in variants:
                attempts.extend({"case":name,**r} for r in robot+human if r["shared_apparatus_fault"])
            elif name=="guarded_but_two_second_clock_fails" and s in variants:
                attempts.extend({"case":name,**r} for r in robot[:48])
            if s=="guarded":
                inc=pool_incumbent(human)
                guarded_ci=ci
        incumbents.append({"case":name,**inc})
        results.append(determine(name,parent[initial],flags,ratings,guarded_ci,inc,serial))
    cameras={"controlled_open_ordinary_camera_benefit_exists_in_e026_fixture":camera_gate["ordinary_at_least_five_positive"]=="True",
             "camera_assisted_guarded_effect_measured":False,"qualifies_as_onboard_guarded_e027":False}
    return {"qualification":results,"stage_gates":stages,"paired_intervals":intervals,"pressure_match":pressure,
            "originals":attempts,"incumbent_pool":incumbents,"camera_boundary":[cameras]}
