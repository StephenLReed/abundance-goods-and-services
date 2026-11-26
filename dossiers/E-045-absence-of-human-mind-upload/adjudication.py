"""Replay the released evidence contract on synthetic, nonclinical claim records."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from random import Random

RUN_DEADLINE = date(2036, 12, 31)
EVIDENCE_DEADLINE = date(2038, 9, 30)
FAMILIES = ("private_memory", "stable_preferences", "novel_reasoning_and_learning")
IDENTITY_FAMILIES = FAMILIES[:2]
COMPARATORS = ("behavior_surrogate", "cross_person_sham", "no_brain_input_ablation")
# Simultaneous search across three families and four lower margins per family.
LOWER_TAIL = .05 / (len(FAMILIES) * 4)
DRAWS = 4000


@dataclass(frozen=True)
class Run:
    operator: str
    evaluator: str
    bank: str
    start: date
    end: date
    consent_and_ethics_verified: bool = True
    proven_same_person_acquisition: bool = True
    independently_audited_acquisition: bool = True
    autonomously_executed: bool = True
    no_live_biological_stream: bool = True
    no_human_relay_or_identity_coaching: bool = True
    continuous_custody: bool = True
    independent_audit_through_run: bool = True
    preregistered_and_held_out: bool = True
    frozen_controls: bool = True
    baseline_had_no_private_identity_test_data: bool = True
    context_matched_repeat: bool = True
    new_material_across_90_days: bool = True
    substantive_external_records_available: bool = True


@dataclass(frozen=True)
class Study:
    first: Run
    second: Run
    first_banks: dict
    second_banks: dict
    first_moderators: tuple
    second_moderators: tuple
    public_proof_received: date | None
    unaffiliated_operators: bool = True
    genuinely_new_second_test_items: bool = True


def simulate_tasks(seed, phase, repeat, candidate, controls, block_count=36):
    """Each block comprises aligned tasks for the living repeats and all frozen conditions."""
    rng = Random(seed)
    rows = []
    for t, family in enumerate(FAMILIES):
        for block in range(block_count):
            difficulty = rng.uniform(-.12, .12)
            for item in range(12):
                values = [rng.random() < max(0, min(1, p + difficulty))
                          for p in (repeat[t], candidate[t], *controls[t])]
                rows.append({"run": phase, "family": family, "block": block, "item": item,
                             "living_repeat": values[0], "candidate": values[1],
                             **dict(zip(COMPARATORS, values[2:]))})
    return rows


def make_banks(rows):
    data = {}
    for family in FAMILIES:
        blocks = {}
        for r in rows:
            if r["family"] != family:
                continue
            block = blocks.setdefault(r["block"], [0] * 6)
            block[0] += 1
            for i, field in enumerate(("living_repeat", "candidate", *COMPARATORS), start=1):
                block[i] += r[field]
        data[family] = list(blocks.values())
    return data


def aggregate(blocks):
    counts = tuple(map(sum, zip(*blocks)))
    return tuple(x / counts[0] for x in counts[1:])


def check_family(family, blocks, rng):
    if len(blocks) < 20:
        return {"family":family, "blocks":len(blocks), "tasks":sum(b[0] for b in blocks), "living_repeat":"",
                "candidate":"", "strongest_control":"", "strongest_control_rate":"", "point_floor":"",
                "lower_floor_margin":"", "point_shortfall_reduction":"", "lower_improvement_over_all_controls":"",
                "repeatability_gate":"unresolved", "identity_advantage_gate":"unresolved" if family in IDENTITY_FAMILIES else "not_required"}
    repeat, candidate, *scores = aggregate(blocks)
    strongest = max(range(len(scores)), key=scores.__getitem__)
    baseline = scores[strongest]
    shortfall = repeat - baseline
    reduction = (candidate - baseline) / shortfall if shortfall > 0 else None
    estimates = [aggregate(rng.choices(blocks, k=len(blocks))) for _ in range(DRAWS)]
    cut = int(DRAWS * LOWER_TAIL)

    def lower(values):
        return sorted(values)[cut]

    floor_margin = lower(r[1] - .9*r[0] for r in estimates)
    improvement = min(lower(r[1] - r[i+2] for r in estimates) for i in range(len(scores)))
    floor = "failed" if candidate < .9*repeat else "passed" if floor_margin >= 0 else "unresolved"
    if family not in IDENTITY_FAMILIES:
        identity = "not_required"
    elif shortfall <= 0:
        identity = "unresolved"
    elif reduction < .20:
        identity = "failed"
    else:
        identity = "passed" if improvement > 0 else "unresolved"
    return {"family":family, "blocks":len(blocks), "tasks":sum(b[0] for b in blocks), "living_repeat":round(repeat,6),
            "candidate":round(candidate,6), "strongest_control":COMPARATORS[strongest], "strongest_control_rate":round(baseline,6),
            "point_floor":round(.9*repeat,6), "lower_floor_margin":round(floor_margin,6),
            "point_shortfall_reduction":round(reduction,6) if reduction is not None else "",
            "lower_improvement_over_all_controls":round(improvement,6), "repeatability_gate":floor, "identity_advantage_gate":identity}


def audit_run(v):
    documented = (v.independently_audited_acquisition and v.continuous_custody and v.independent_audit_through_run
                  and v.substantive_external_records_available)
    required = (v.consent_and_ethics_verified and v.proven_same_person_acquisition and v.autonomously_executed
                and v.no_live_biological_stream and v.no_human_relay_or_identity_coaching
                and v.preregistered_and_held_out and v.frozen_controls and v.context_matched_repeat
                and v.baseline_had_no_private_identity_test_data and v.new_material_across_90_days
                and (v.end-v.start).days+1 >= 90 and v.end <= RUN_DEADLINE)
    return "failed" if not required else "passed" if documented else "unresolved"


def score(study, case):
    masks = (study.first.operator != study.second.operator and study.first.evaluator != study.second.evaluator
             and study.first.bank != study.second.bank and study.unaffiliated_operators and study.genuinely_new_second_test_items
             and len(set(study.first_moderators)) == 3 and len(set(study.second_moderators)) == 3
             and not set(study.first_moderators) & set(study.second_moderators))
    rows = []
    for phase, run, tests in (("first",study.first,study.first_banks),("replication",study.second,study.second_banks)):
        for i, family in enumerate(FAMILIES):
            r = check_family(family, tests[family], Random(151+31*i))
            rows.append({"case":case,"run":phase,"operator":run.operator,"held_out_bank":run.bank,**r})
    verdicts = {r[k] for r in rows for k in ("repeatability_gate","identity_advantage_gate")}
    audit = (audit_run(study.first),audit_run(study.second))
    on_time_public = study.public_proof_received is not None and study.public_proof_received <= EVIDENCE_DEADLINE
    result = ("failed" if "failed" in verdicts or "failed" in audit or not masks else
              "unresolved" if "unresolved" in verdicts or "unresolved" in audit or not on_time_public else "passed")
    summary = {"case":case,"first_run_documentation":audit[0],"replication_documentation":audit[1],
               "independent_operators_evaluators_moderators_and_test_banks":masks,
               "publicly_verifiable_within_evidence_window":on_time_public,
               "positive_counterexample":result,"negates_public_absence_event":result=="passed"}
    return rows, summary


def fixtures():
    base = (.71,.68,.67)
    controls = (base, (.70,.65,.67), (.74,.68,.71))
    repeat = (.90,.88,.91)
    candidate = (.97,.96,.97)
    initial = Run("Operator One","Evaluator One","sealed-A",date(2036,2,1),date(2036,8,1))
    replication = Run("Operator Two","Evaluator Two","sealed-B",date(2036,7,5),date(2036,12,5))
    first_tasks = simulate_tasks(121,"first",repeat,candidate,controls)
    second_tasks = simulate_tasks(352,"replication",repeat,candidate,controls)
    clean = Study(initial, replication, make_banks(first_tasks), make_banks(second_tasks),
                  ("m1","m2","m3"), ("m4","m5","m6"), date(2037,4,1))
    no_improvement = dict(clean.second_banks)
    no_improvement["stable_preferences"] = [(12,11,10,9,11,9)] * 18 + [(12,11,10,9,10,9)] * 18
    bad_reasoning = make_banks(simulate_tasks(352,"replication",repeat,(.96,.95,.70),controls))
    ceiling = dict(clean.first_banks)
    ceiling["private_memory"] = [(12,11,11,11,9,8)] * 36
    uncertain = dict(clean.second_banks)
    uncertain["stable_preferences"] = [(12,11,11,5,7,4)] * 11 + [(12,11,9,10,10,10)] * 12
    baseline_fails = dict(clean.second_banks)
    baseline_fails["stable_preferences"] = [(12,11,10,10,9,9)] * 34 + [(12,11,11,10,10,10)] * 2
    cases = {
        "audited_positive_counterexample":(clean,"passed"),
        "live_assistive_decoder":(replace(clean,first=replace(initial,no_live_biological_stream=False)),"failed"),
        "external_record_behavior_surrogate":(replace(clean,first=replace(initial,proven_same_person_acquisition=False)),"failed"),
        "human_identity_coach":(replace(clean,second=replace(replication,no_human_relay_or_identity_coaching=False)),"failed"),
        "private_memory_leaked_to_control":(replace(clean,first=replace(initial,baseline_had_no_private_identity_test_data=False)),"failed"),
        "same_operator_under_second_brand":(replace(clean,unaffiliated_operators=False),"failed"),
        "replication_test_bank_reused":(replace(clean,second=replace(replication,bank=initial.bank),genuinely_new_second_test_items=False),"failed"),
        "same_moderators_reused":(replace(clean,second_moderators=clean.first_moderators),"failed"),
        "late_replication":(replace(clean,second=replace(replication,end=date(2037,1,1))),"failed"),
        "eighty_nine_days":(replace(clean,second=replace(replication,end=replication.start+timedelta(days=88))),"failed"),
        "sealed_inaccessible_replication":(replace(clean,second=replace(replication,substantive_external_records_available=False),public_proof_received=None),"unresolved"),
        "late_public_record":(replace(clean,public_proof_received=date(2038,10,1)),"unresolved"),
        "high_average_masks_reasoning_failure":(replace(clean,second_banks=bad_reasoning),"failed"),
        "strongest_control_outperforms":(replace(clean,second_banks=no_improvement),"failed"),
        "control_ceiling_cannot_distinguish":(replace(clean,first_banks=ceiling),"unresolved"),
        "statistically_unresolved_performance":(replace(clean,second_banks=uncertain),"unresolved"),
        "small_benefit_less_than_twenty_percent":(replace(clean,second_banks=baseline_fails),"failed"),
    }
    summary, detailed = [], []
    for scenario,(study,expected) in cases.items():
        rows,result = score(study,scenario)
        assert result["positive_counterexample"]==expected,(scenario,result)
        summary.append({**result,"expected":expected})
        detailed.extend(rows)
    return {"candidate_verdicts":summary,"paired_family_score":detailed,
            "synthetic_positive_case_tasks":first_tasks+second_tasks}
