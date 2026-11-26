"""Synthetic original-assignment, crossed-cluster and architecture acceptance for E-025."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import ceil
from random import Random
from statistics import fmean as mean, median

COURTS = ("familiar", "held_out")
COHORTS = ("recreational", "trained", "elite")
POSITIONS = (
    ("mid_left", "mid", 4.25), ("mid_top", "mid", 5.05), ("mid_right", "mid", 5.65),
    ("three_left_corner", "three", 6.75), ("three_top", "three", 7.29), ("three_right_arc", "three", 7.32),
)
ENDPOINTS = ("pooled", "held_out", "mid", "three")
FAMILY = (("recreational", "pooled"), ("trained", "pooled"), ("elite", "pooled"),
          ("trained", "held_out"), ("trained", "mid"), ("trained", "three"))
DAYS = 6
REPS = 8
DRAWS = 2400
ALPHA = .05
PROGRAM_CEILING = .12


def fixtures():
    yield "trained", (.756, .685), {}
    yield "elite_clear", (.89, .83), {}
    yield "recreational_only", (.62, .513), {}
    yield "familiar_compensates", (.81, .75), {"holdout_penalty":.23}
    yield "mid_compensates", (.91, .51), {}
    yield "small_unresolved_margin", (.669, .572), {}
    yield "day_variation", (.81, .76), {"court_day_swing":.255}
    yield "planting_is_not_a_jump", (.90,.84), {"stays_planted":True}
    yield "too_few_sessions", (.9,.84), {"days":2}
    yield "unfrozen_unfamiliar_court", (.89,.83), {"policy_unfrozen":True}
    yield "external_coordinates", (.86,.8), {"external":True}
    yield "missing_human_group", (.86,.8), {"missing_stratum":True}
    yield "single_reviewer", (.86,.8), {"one_reviewer":True}
    yield "unit_swap", (.86,.8), {"unit_swap":True}
    yield "missing_original_assignment", (.86,.8), {"missing_record":True}
    yield "extra_warmup_on_holdout", (.86,.8), {"unequal_practice":True}
    yield "count_only_releases_misses_failure", (.9,.86), {"poor_execution":True}
    yield "logged_common_feeder_failure", (.82,.75), {"feeder_failure":True}


def human_panel():
    subjects=[]
    for ci,cohort in enumerate(COHORTS):
        for stratum in ("women","men"):
            for index in range(12):
                alias=f"{cohort}-{stratum}-{index+1:02}"
                subjects.append({"id":alias,"cohort":cohort,"weight_group":stratum,"age":19+(7*index+ci)%26,
                                 "independent_site":f"{cohort}-recruit-{index%5+1}",
                                 "preregistered_match_credentials":("recent_habitual","competitive_roster","national_or_professional")[ci]})
    return subjects


def compose_attempt(unit, group, architecture, ci, day, p, slot, rng, probability, *, flags=None):
    flags=flags or {}
    court=COURTS[ci]
    position,shot_range,distance=POSITIONS[p]
    shared_fault=flags.get("feeder_failure") and ci==1 and day==2 and p==1
    issue_roll=rng.random()
    issue=("missed_receipt" if issue_roll<.012 else "late_release" if issue_roll<.020 else
           "foot_fault" if issue_roll<.027 else "uncontrolled_landing" if issue_roll<.032 else "")
    if flags.get("poor_execution") and slot%4==0:
        issue="uncontrolled_landing"
    if flags.get("stays_planted"):
        issue="no_airborne_release"
    if shared_fault:
        issue="matched_feeder_fault"
    catch=issue not in ("missed_receipt","matched_feeder_fault")
    release_s=(4.16 if issue=="late_release" else round(1.6+rng.random()*1.21,4)) if catch else None
    unsupported=issue not in ("no_airborne_release","matched_feeder_fault","missed_receipt")
    raw_make=release_s is not None and rng.random()<probability
    valid=not issue and catch and release_s is not None and release_s<=4
    return {"unit":unit,"group":group,"architecture":architecture,"court":court,"day":day+1,
            "position":position,"range":shot_range,"rim_distance_m":distance,"assignment":slot,"validated_feed":not shared_fault,
            "caught":catch,"release_after_feed_s":release_s,"both_feet_off_floor_at_release":unsupported and architecture!="planted",
            "eligible_release_architecture":((unsupported and architecture!="planted") or architecture=="planted") and catch,
            "no_assist_or_field_intervention":issue!="uncontrolled_landing","controlled_landing":issue!="uncontrolled_landing" and catch,
            "actual_basket_entry":raw_make,"valid_execution":valid,"practical_make":valid and raw_make,"original_failure":issue}


def human_attempts(subjects, common_fault=False):
    rng=Random(190339)
    for s in subjects:
        ci=COHORTS.index(s["cohort"])
        bias=rng.gauss(0,.077)
        offset=(-.014 if s["weight_group"]=="women" else .014)
        for court in range(2):
            for day in range(DAYS):
                for p in range(6):
                    baseline=(.497,.644,.756)[ci]+bias+offset
                    prob=baseline-(.135 if p>=3 else 0)-.021*court+.014*((p+1)%3-1)+.012*((day+court)%3-1)
                    yield compose_attempt(s["id"],s["cohort"],"human_jump",court,day,p,1,rng,prob,flags={"feeder_failure":common_fault})


def robot_attempts(p, flags, seed=4841, name="jump"):
    rng=Random(seed)
    for court in range(2):
        for day in range(flags.get("days",DAYS)):
            for pos in range(6):
                for rep in range(REPS):
                    unit=f"{name}-serial-01" if not (flags.get("unit_swap") and court==1 and day==2) else f"{name}-replacement"
                    swing=flags.get("court_day_swing",.02)*(-1 if day%2 else 1)
                    prob=p[pos>=3]-.01*court-flags.get("holdout_penalty",0)*court+swing+.011*((pos+1)%3-1)
                    yield compose_attempt(unit,"candidate" if name=="jump" else "comparator",name,court,day,pos,rep+1,rng,prob,flags=flags)


def first_fifty():
    """Two prespecified witnessed sessions of the standalone physical-execution pilot."""
    out=[]
    for court, day in ((0,0),(1,0)):
        originals=[r for r in robot_attempts((.65,.61),{},seed=8821) if r["court"]==COURTS[court] and r["day"]==day+1]
        outcomes=[]
        for rep in range(1,REPS+1):
            outcomes.extend(r for r in originals if r["assignment"]==rep)
        out.extend(outcomes[:25])
    return out


def summarize(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r["unit"],r["court"],r["day"]].append(r)
    series=defaultdict(dict)
    for (unit,court,day),shots in groups.items():
        series[unit][COURTS.index(court),day-1]=tuple(
            mean(r["practical_make"] for r in shots if r["range"]==shot_range) for shot_range in ("mid","three")
        )
    return dict(series)


def project_scorer(series):
    @lru_cache(maxsize=None)
    def average(court,selected):
        returns=[series[court,day] for day in selected]
        return tuple(mean(r[i] for r in returns) for i in range(2))

    def measure(blocks):
        familiar,held_out=(average(i,blocks[i]) for i in range(2))
        mid,three=tuple((a+b)/2 for a,b in zip(familiar,held_out))
        return ((mid+three)/2,mean(held_out),mid,three)

    return measure


def groups_by_stratum(subjects):
    return {cohort:[
        [s["id"] for s in subjects if s["cohort"]==cohort and s["weight_group"]==stratum]
        for stratum in ("women","men")
    ] for cohort in COHORTS}


def stratum_balanced_median(scores):
    if len(scores[0])==len(scores[1]):
        return median(scores[0]+scores[1])
    ordered=sorted((value,.5/len(group)) for group in scores for value in group)
    weight=0
    for index,(value,share) in enumerate(ordered):
        weight+=share
        if abs(weight-.5)<1e-10:
            return (value+ordered[index+1][0])/2
        if weight>.5:
            return value


def nominal_inference(robot_rows,subjects,people_rows):
    robots=summarize(robot_rows)
    people=summarize(people_rows)
    subject_groups=groups_by_stratum(subjects)
    # Only invoked after the original protocol gate and with a single fixed unit.
    shooter=project_scorer(next(iter(robots.values())))
    scorers={alias:project_scorer(data) for alias,data in people.items()}
    original=(tuple(range(DAYS)),)*2
    positions={key:i for i,key in enumerate(ENDPOINTS)}

    def comparisons(blocks,panel):
        actual=shooter(blocks)
        medians={}
        for cohort,groups in panel.items():
            people_scores=[[scorers[tag](blocks) for tag in subset] for subset in groups]
            relevant=(key for same,key in FAMILY if same==cohort)
            for kind in relevant:
                col=positions[kind]
                medians[cohort,kind]=stratum_balanced_median([[r[col] for r in subset] for subset in people_scores])
        return [(actual[positions[which]],medians[cohort,which]) for cohort,which in FAMILY]

    point=comparisons(original,subject_groups)
    samples=[[] for _ in FAMILY]
    rng=Random(205363)
    for _ in range(DRAWS):
        blocks=tuple(tuple(sorted(rng.choices(range(DAYS),k=DAYS))) for _ in COURTS)
        panel={cohort:[rng.choices(group,k=len(group)) for group in groups] for cohort,groups in subject_groups.items()}
        for results,(robot,human) in zip(samples,comparisons(blocks,panel)):
            results.append(robot-human)
    # Same draw lifts a common day on both sides. Fixed balanced participant
    # enrollment retains independent resampling within each declared stratum.
    for (cohort,which),(robot,human),results in zip(FAMILY,point,samples):
        delta=robot-human
        lower=sorted(results)[max(0,ceil(ALPHA/len(FAMILY)*DRAWS)-1)]
        leave_day=[]
        for i in range(DAYS):
            blocks=(tuple(j for j in range(DAYS) if j!=i),)*2
            dropped=comparisons(blocks,subject_groups)[FAMILY.index((cohort,which))]
            leave_day.append(dropped[0]-dropped[1])
        yield {"cohort":cohort,"endpoint":which,"robot_accuracy":round(robot,6),"human_median":round(human,6),
               "gain_pp":round(100*delta,6),"simultaneous_lower95_pp":round(100*lower,6),
               "min_point_gain_drop_day_pp":round(100*min(leave_day),6),"raw_endpoint_pass":lower>0,
               "interval_adequate":max(leave_day)-min(leave_day)<=PROGRAM_CEILING}


def benchmark(case,robot,subjects,human,flags, *, mode="jump"):
    enrolled=groups_by_stratum(subjects)
    scheduled={(r["court"],r["day"]) for r in robot}
    counts=Counter(r["unit"] for r in human)
    def unique_assignment(rows):
        return len({(r["unit"],r["court"],r["day"],r["position"],r["assignment"]) for r in rows})==len(rows)

    complete_robot=len(robot)==2*DAYS*len(POSITIONS)*REPS and unique_assignment(robot)
    complete_human=all(counts[s["id"]]==2*DAYS*len(POSITIONS) for s in subjects) and unique_assignment(human)
    prerequisite={
        "no_external_control":not flags.get("external",False),"frozen_before_holdout":not flags.get("policy_unfrozen",False),
        "same_preregistered_orientation_and_practice":not flags.get("unequal_practice",False),
        "all_frozen_original_records_retained":complete_robot and complete_human,
        "independent_observers":1 if flags.get("one_reviewer") else 2,"fixed_candidate_unit":len({r["unit"] for r in robot})==1,
        "original_robot_attempts":len(robot),
        "distinct_familiar_sessions":sum(k[0]=="familiar" for k in scheduled),
        "distinct_holdout_sessions":sum(k[0]=="held_out" for k in scheduled),
        "declared_three_human_cohorts":all(all(len(names)>=12 for names in group) for group in enrolled.values()),
        "minimum_attempts_per_person":min(counts.values()),
        "original_valid_execution_share":round(mean(r["valid_execution"] for r in robot),6),
    }
    qualifies=(prerequisite["no_external_control"] and prerequisite["frozen_before_holdout"] and complete_robot and complete_human and
               prerequisite["same_preregistered_orientation_and_practice"] and
               prerequisite["independent_observers"]>=2 and prerequisite["fixed_candidate_unit"] and len(robot)>=480 and
               prerequisite["distinct_familiar_sessions"]==DAYS and prerequisite["distinct_holdout_sessions"]==DAYS and
               prerequisite["declared_three_human_cohorts"] and prerequisite["minimum_attempts_per_person"]>=60)
    outcomes=list(nominal_inference(robot,subjects,human)) if qualifies else []
    passes={(r["cohort"],r["endpoint"]):r["raw_endpoint_pass"] and r["interval_adequate"] for r in outcomes}
    rec=passes.get(("recreational","pooled"),False)
    independent_trained=passes.get(("trained","pooled"),False)
    trained=rec and independent_trained
    independent_elite=passes.get(("elite","pooled"),False)
    execution=prerequisite["original_valid_execution_share"]>=.9
    accepted=qualifies and execution
    gate={"case":case,"architecture":mode,**prerequisite,"matched_protocol_valid":qualifies,
          "sequence_gate_for_claim":execution,"pooled_raw_basket":round(mean(r["actual_basket_entry"] for r in robot),6),
          "pooled_all_original_practical":round(mean(r["practical_make"] for r in robot),6),
          "recreational":accepted and rec,"trained_independent":accepted and independent_trained,"trained_nested":accepted and trained,
          "elite_independent":accepted and independent_elite,"elite_nested":accepted and trained and independent_elite,
          "heldout_trained_independent":accepted and passes.get(("trained","held_out"),False),
          "heldout_joint_with_overall":accepted and trained and passes.get(("trained","held_out"),False),
          "both_ranges_with_trained":accepted and trained and all(passes.get(("trained",n),False) for n in ("mid","three")),
          "interval_status":"not_evaluated" if not qualifies else "indeterminate_day_sensitivity" if any(not v["interval_adequate"] for v in outcomes) else "evaluated"}
    return gate,[{"case":case,"architecture":mode,**r} for r in outcomes]


def pair_modes(human,subjects,primary_gates,base):
    gate_lookup={r["case"]:r for r in primary_gates}
    for case,jump_name,plant_accuracy,swing in (
        ("planted_leads","trained",(.91,.86),.02),("jump_leads","elite_clear",(.74,.70),.02),
        ("equivalent","trained",(.751,.693),.021),("unresolved_variation","elite_clear",(.87,.84),.245),
        ("only_planted_qualifies","recreational_only",(.9,.85),.02),("neither_qualifies","recreational_only",(.58,.45),.02),
        ("only_jump_qualifies","trained",(.58,.45),.02),
    ):
        jump=base[jump_name]
        plant=list(robot_attempts(plant_accuracy,{"court_day_swing":swing},seed=4841,name="planted"))
        plant_gate,_=benchmark(case,plant,subjects,human,{},mode="planted")
        jpass=gate_lookup[jump_name]["trained_nested"]
        ppass=plant_gate["trained_nested"]
        point=lo=hi=None
        if jpass and ppass:
            a,b=(project_scorer(next(iter(summarize(x).values()))) for x in (plant,jump))
            blocks=(tuple(range(DAYS)),)*2
            point=a(blocks)[0]-b(blocks)[0]
            rng=Random(2025040)
            distribution=[]
            for _ in range(DRAWS):
                chosen=tuple(tuple(sorted(rng.choices(range(DAYS),k=DAYS))) for _ in COURTS)
                distribution.append(a(chosen)[0]-b(chosen)[0])
            sorted_gains=sorted(distribution)
            lo=sorted_gains[ceil(.025*DRAWS)-1]
            hi=sorted_gains[ceil(.975*DRAWS)-1]
            if lo>=-.05 and hi<=.05:
                result="demonstrated_equivalence"
            elif lo>0:
                result="planted_leads"
            elif hi<0:
                result="jump_leads"
            else:
                result="unresolved_head_to_head"
        elif jpass or ppass:
            result="planted_availability_priority" if ppass else "jump_availability_priority"
        else:
            result="neither_qualifies"
        yield {"case":case,"jump_passes_both_cohorts":jpass,"planted_passes_both_cohorts":ppass,
               "planted_minus_jump_pp":round(100*point,5) if point is not None else "",
               "paired_two_sided_lower95_pp":round(100*lo,5) if lo is not None else "",
               "paired_two_sided_upper95_pp":round(100*hi,5) if hi is not None else "","result":result}


def benchmark_replay():
    subjects=human_panel()
    human=list(human_attempts(subjects))
    case_gates,intervals,originals,blocks,distribution=[],[],[],[],[]
    robot_panels={}
    for case,accuracy,flags in fixtures():
        people=[s for s in subjects if s["id"]!="elite-women-12" or not flags.get("missing_stratum")]
        observed=list(human_attempts(people,common_fault=True)) if flags.get("feeder_failure") else human
        if flags.get("missing_stratum"):
            observed=[r for r in observed if r["unit"]!="elite-women-12"]
        robot=list(robot_attempts(accuracy,flags))
        if flags.get("missing_record"):
            del robot[8]
        robot_panels[case]=robot
        gate,comparisons=benchmark(case,robot,people,observed,flags)
        case_gates.append(gate)
        intervals.extend(comparisons)
        if case in ("trained","logged_common_feeder_failure"):
            originals.extend({"case":case,**r} for r in robot)
            originals.extend({"case":case,**r} for r in observed if case=="trained" or r["original_failure"]=="matched_feeder_fault")
        sums=defaultdict(list)
        for r in robot:
            sums[r["court"],r["day"],r["position"],r["range"]].append(r)
        for (court,day,position,shot_range),rows in sums.items():
            fail=Counter(r["original_failure"] for r in rows if r["original_failure"])
            blocks.append({"case":case,"court":court,"day":day,"position":position,"range":shot_range,"assigned":len(rows),
                           "valid":sum(r["valid_execution"] for r in rows),"raw_baskets":sum(r["actual_basket_entry"] for r in rows),
                           "practical_makes":sum(r["practical_make"] for r in rows),"failures":"|".join(f"{k}:{n}" for k,n in sorted(fail.items()))})
    for person in subjects:
        scores=project_scorer(summarize([r for r in human if r["unit"]==person["id"]])[person["id"]])((tuple(range(DAYS)),)*2)
        distribution.append({**person, **{key:round(value,6) for key,value in zip(ENDPOINTS,scores)}})
    physical=first_fifty()
    early=sum(r["valid_execution"] and r["both_feet_off_floor_at_release"] and r["controlled_landing"] for r in physical)
    return {"protocol_gates":case_gates,"paired_intervals":intervals,"originals":originals,"robot_blocks":blocks,
            "human_distribution":distribution,"architecture_matched":list(pair_modes(human,subjects,case_gates,robot_panels)),
            "physical_first_fifty":physical,"physical_milestone":[{"originals":len(physical),"valid_airborne":early,
            "distinct_sessions":len({(r["court"],r["day"]) for r in physical}),"covers_two_ranges":len({r["range"] for r in physical})==2,
            "pass":early>=45 and len({r["court"] for r in physical})==2}]}
