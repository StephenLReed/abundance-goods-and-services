"""Score calendar-quarter courses and common patients, independently from billing."""

from collections import Counter
from datetime import datetime, timedelta
from random import Random


def receipts(plan, division_names, invited):
    base_seed = 190312
    for index in range(invited):
        rng = Random(base_seed + index)
        division = division_names[index % plan.get("division_count",len(division_names))]
        initial_b = rng.random() < plan["b_share"]
        for q in range(1, 5):
            if q < plan["first_q"]:
                continue
            participation = plan["new_per_invited"] if q==plan["first_q"] else min(plan["new_per_invited"],plan["return_share"])
            if rng.random()>=participation:
                continue
            configured_b = initial_b
            if q > plan["first_q"] and rng.random() < plan["switch_share"]:
                configured_b = rng.random() < plan.get("next_b_share",plan["b_share"])
            config = "B" if configured_b else "A"
            person = index + (plan.get("id_shift",0) if q%2==0 else 0)
            endpoint = datetime(2036,(q-1)*3+2,12,12) + timedelta(days=rng.randrange(10))
            valid_evidence = not plan.get("unverified",False)
            simulated_hours = plan["hours"] if rng.random()<plan["first_complete"] else 28
            if simulated_hours!=plan["hours"]:
                yield person, division, config, endpoint-timedelta(hours=simulated_hours), endpoint, simulated_hours, valid_evidence
                if rng.random()>=plan["retry_share"] or rng.random()>=plan["retry_success"]:
                    continue
                endpoint += timedelta(days=7)
            start = endpoint-timedelta(hours=plan["hours"])
            yield person, division, config, start, endpoint, plan["hours"], valid_evidence
            if index % 15 == 0:
                next_end = endpoint + timedelta(days=9)
                yield person, division, "A" if config=="B" else "B", next_end-timedelta(hours=plan["hours"]), next_end, plan["hours"], valid_evidence


def completion_quarter(start, end, observed_hours, minimum_hours, attested):
    if not attested or start.year!=2036 or end.year!=2036 or observed_hours<minimum_hours:
        return None
    if (end-start).total_seconds() < minimum_hours*3600:
        return None
    return (end.month-1)//3+1


def pair_stats(name, records, minimum_hours, criteria):
    distinct, attempts, discarded = [dict() for _ in range(4)], [0]*4, [0]*4
    for person, division, config, start, end, exposure, attested in records:
        offered_q = (end.month-1)//3
        attempts[offered_q] += 1
        q = completion_quarter(start,end,exposure,minimum_hours,attested)
        if q is None:
            discarded[offered_q] += 1
            continue
        person_by_q = distinct[q-1]
        previous = person_by_q.get(person)
        if previous is None or previous[0] > end:
            person_by_q[person] = (end,division,config)
    for i in range(3):
        earlier, later = distinct[i], distinct[i+1]
        common = earlier.keys() & later.keys()
        a = Counter(earlier[k][2] for k in common)
        b = Counter(later[k][2] for k in common)
        divisions = {earlier[k][1] for k in common} | {later[k][1] for k in common}
        a_both = {k for k in common if earlier[k][2]==later[k][2]=="A"}
        a_divisions = {earlier[k][1] for k in a_both} | {later[k][1] for k in a_both}
        mix = min(a["A"],a["B"],b["A"],b["B"])/len(common) if common else 0
        count_gate = len(common) >= criteria["repeat_patients"] and len(divisions) >= criteria["divisions"]
        yield {"case":name,"minimum_qualifying_hours":minimum_hours,"earlier_quarter":i+1,"later_quarter":i+2,
               "first_quarter_attempts":attempts[i],"second_quarter_attempts":attempts[i+1],
               "first_quarter_rejected_courses":discarded[i],"second_quarter_rejected_courses":discarded[i+1],
               "first_quarter_distinct":len(earlier),"second_quarter_distinct":len(later),"common_distinct":len(common),
               "first_A":a["A"],"first_B":a["B"],"second_A":b["A"],"second_B":b["B"],"divisions":len(divisions),
               "divisions":len(divisions),"same_A_both_quarters":len(a_both),"same_A_divisions":len(a_divisions),
               "minimum_quarter_config_share":round(mix,7),"count_and_geography_gate":count_gate,
               "complete_repeat_and_mix_gate":count_gate and mix>=criteria["min_config_share"]}


def high_size(plan, divisions, criteria, target):
    # Establish the exact threshold order statistic once instead of replaying all sizes.
    candidate_pool = 2 * target
    early, late = set(), set()
    for person, _, _, start, end, exposure, attested in receipts(plan,divisions,candidate_pool):
        quarter = completion_quarter(start,end,exposure,criteria["hours"],attested)
        if quarter==3:
            early.add(person)
        elif quarter==4:
            late.add(person)
    intersection = sorted(early & late)
    if len(intersection)<target:
        raise ValueError("Candidate pool cannot generate the repeat-use target")
    return intersection[target-1]+1
