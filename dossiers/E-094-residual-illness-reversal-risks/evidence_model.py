"""Synthetic national rates and landmark follow-up for independent safety assessment."""

from datetime import date
from math import exp, log, sqrt


def inherit(cases):
    resolved = {}
    for name, options in cases.items():
        changes = options.copy()
        primary = resolved[changes.pop("inherit")] if "inherit" in changes else {}
        resolved[name] = {**primary, **changes}
    return resolved


def apportion(total, fractions):
    counts = []
    previous = 0
    accrued = 0.0
    for share in fractions[:-1]:
        accrued += share
        point = round(total * accrued)
        counts.append(point - previous)
        previous = point
    return [*counts, total - previous]


def acute_episode(presentation):
    """Adjudicate a compact test record. Episode linkage is a separate input."""
    adult, stable_days, traumatic, severe_failure, life_support_h, death_h = presentation
    endpoints = [h for h in (life_support_h, death_h) if h is not None]
    return adult and stable_days >= 30 and not traumatic and severe_failure and any(0 <= h <= 48 for h in endpoints)


def acute_receipts():
    trials = {
        "verified_life_support": ((True, 30, False, True, 48.0, None), "s1"),
        "contiguous_transfer": ((True, 30, False, True, 48.0, None), "s1"),
        "same_episode_readmission": ((True, 30, False, True, None, 37.0), "s1"),
        "separate_eligible_presentation": ((True, 42, False, True, None, 2.0), "s2"),
        "late_life_support": ((True, 42, False, True, 48.1, None), "s3"),
        "known_instability": ((True, 29, False, True, 17.0, None), "s4"),
        "clearly_traumatic": ((True, 83, True, True, 4.0, None), "s5"),
        "no_severe_new_failure": ((True, 43, False, False, 1.0, None), "s6"),
        "underage": ((False, 560, False, True, 4.0, None), "s7"),
        "pre_first_presentation_time": ((True, 100, False, True, -1.0, None), "s8"),
    }
    seen = set()
    for label, (facts, episode) in trials.items():
        eligible = acute_episode(facts)
        keep = eligible and episode not in seen
        if keep:
            seen.add(episode)
        yield {"fixture": label, "episode_key": episode, "eligibility": eligible, "increment_unique": keep}


def national(config):
    weights = {age: data[0] / 203852188 for age, data in config["acute_ages"].items()}
    normalizer = sum(weights[age] * data[2] for age, data in config["acute_ages"].items())
    settings = config["limits"]
    age_rows, regional, summaries = [], [], []
    for case, plan in inherit(config["national"]).items():
        lower, upper, variance = 0, 0, 0
        unique = potential = 0
        for year, period, population_factor in ((2035, 1.025, .996), (2036, .975, 1.004)):
            for age, (_, population, profile) in config["acute_ages"].items():
                resident_count = round(population * population_factor)
                age_rate = plan["acute_rate"] * profile * period / normalizer
                count = round(resident_count * age_rate / 100000)
                uncertain = round(count * plan["unknown_acute_share"])
                observed = count - uncertain
                copies = round(observed * .26)
                adj = weights[age] * 100000 / resident_count / 2
                lower += observed * adj
                upper += count * adj
                variance += count * adj ** 2
                unique += observed
                potential += uncertain
                age_rows.append({"case": case, "year": year, "age": age, "official_adult_weight": round(weights[age], 10),
                                 "planning_adult_population": resident_count, "linkable_raw_event_records": observed + copies,
                                 "extra_records_for_contiguous_episodes": copies, "verified_distinct_acute_episodes": observed,
                                 "additional_possible_episodes": uncertain})
                names = list(config["region_shares"])
                shares = list(config["region_shares"].values())
                by_region = zip(names, apportion(resident_count, shares), apportion(observed, shares),
                                apportion(uncertain, shares), strict=True)
                for region, represented, verified, missing in by_region:
                    regional.append({"case": case, "year": year, "age": age, "region": region,
                                     "adult_person_years": represented, "observed_episodes": verified,
                                     "possible_episodes": missing})
        margin = 1.96 * sqrt(1.35 * variance)
        lcb, ucb = max(0, lower - margin), upper + margin
        rare = "unresolved"
        if plan["compatible_linkage"]:
            if lcb >= settings["acute_low"] and ucb <= settings["acute_high"]:
                rare = "passes"
            elif lcb > settings["acute_high"] or ucb < settings["acute_low"]:
                rare = "below"
        diagnosed = round(plan["neuro_candidates"] * plan["independent_diagnosis_share"])
        documented = round(diagnosed * plan["progression_flare_recovery_share"])
        ongoing = round(documented * plan["ongoing_care_share"])
        summaries.append({"case": case, "neurological_screened": plan["neuro_candidates"], "independent_diagnosis": diagnosed,
                          "documented_progression_flare_and_recovery": documented, "independent_and_in_ongoing_care": ongoing,
                          "neuro_gate": "passes" if ongoing >= settings["neuro_people"] else "below",
                          "acute_observed_lower_rate": round(lower, 6), "acute_possible_upper_rate": round(upper, 6),
                          "acute_lcb_with_uncertainty": round(lcb, 6), "acute_ucb_with_uncertainty": round(ucb, 6),
                          "observed_distinct_acute_two_years": unique, "possibly_missing_acute_two_years": potential,
                          "compatible_observation_coverage": plan["compatible_linkage"], "rare_acute_gate": rare,
                          "acute_persistence": unique > 0 and plan["compatible_linkage"]})
    return summaries, age_rows, regional


def month_plan(total, month, delay):
    shape = (1, 1, 1, 1, 2, 2, 3, 4, 5, 5, 7, 8, 8, 8, 8, 7, 7, 6, 6, 5, 4, 3, 3, 2) if delay else (1,) * 24
    unit = sum(shape)
    return round(total * sum(shape[:month]) / unit) - round(total * sum(shape[:month-1]) / unit)


def follow_cell(name, arm, stratum, enrolled, rate, death_rate, loss, crossover, months):
    at_risk, deaths, disease, inaccessible, crossed = enrolled, 0, 0, 0, 0
    survival, incidence = 1.0, 0.0
    for month in range(1, months+1):
        cases = month_plan(round(enrolled*rate), month, True)
        other_deaths = month_plan(round(enrolled*death_rate), month, False)
        unknown = month_plan(round(enrolled*loss), month, False)
        crosses = month_plan(round(enrolled*crossover), month, True)
        if at_risk:
            incidence += survival * cases / at_risk
            survival *= 1 - (cases+other_deaths)/at_risk
        following = at_risk-cases-other_deaths-unknown
        if following < 0:
            raise ValueError('Exclusive event groups exceed clinical risk set')
        deaths += other_deaths
        disease += cases
        inaccessible += unknown
        crossed += crosses
        yield {"repeat_case": name, "arm": arm, "stratum": stratum, "month": month, "enrolled": enrolled,
               "start_risk_set": at_risk, "severe_validated_cases": cases, "competing_deaths": other_deaths,
               "unobserved_status": unknown, "later_treatment_crossover_observed_under_original_assignment": crosses,
               "end_risk_set": following, "cumulative_cases": disease, "cum_competing_deaths": deaths,
               "cumulative_unknown": inaccessible, "cumulative_crossovers": crossed, "aj_cumulative_incidence": round(incidence,9)}
        at_risk = following


def risk_summary(cells, weights):
    point = var = known = possible = 0.0
    for row in cells:
        n = row["enrolled"]
        if not n:
            continue
        w = weights[row["stratum"]]
        p = row["aj_cumulative_incidence"]
        point += w*p
        var += w*w*p*(1-p)/n
        known += w*row["cumulative_cases"]/n
        possible += w*(row["cumulative_cases"]+row["cumulative_unknown"])/n
    return point, var, known, possible


def matched(config):
    settings = config["repeat"]
    rules = config["limits"]
    weights = settings["weights"]
    summaries, observations = [], []
    for name, changes in settings["cases"].items():
        case = {**settings["core"], **changes}
        data = {}
        for role in ("exposed", "control"):
            cells = []
            for i, (stratum, enrolled) in enumerate(zip(weights, apportion(case[role], list(weights.values())), strict=True)):
                ratio = case["risk_multiplier"] if role == "exposed" else 1
                crossover = 0 if role == "exposed" else case["control_crossover"]
                cell = list(follow_cell(name,role,stratum,enrolled,settings["control_risks"][i]*ratio,
                                        settings["death_risks"][i],case[f"loss_{role}"],crossover,case["planned_window_months"]))
                observations.extend(cell)
                cells.append(cell[-1])
            data[role] = cells
        exposed, var_e, lower_e, upper_e = risk_summary(data["exposed"],weights)
        control, var_c, lower_c, upper_c = risk_summary(data["control"],weights)
        cases = sum(row["cumulative_cases"] for row in data["exposed"])
        ratio = lo = hi = worst = None
        if exposed and control:
            ratio = exposed/control
            margin = 1.96*sqrt(var_e/exposed**2+var_c/control**2)
            lo, hi = exp(log(ratio)-margin), exp(log(ratio)+margin)
            worst = lower_e/upper_c
        service = (case["e080_three_year_scope"] and case["e080_safety_pass"] and case["e080_routine_completed"]>=1000
                   and case["e080_independent_sites"]>=3 and case["e080_states"]>=2
                   and date.fromisoformat(case["e080_score_date"])<=date(2036,9,30))
        early = (date.fromisoformat(case["second_course_date"])<=date(2034,12,31) and case["verified_same_regimen"]
                 and case["lawful_course"] and case["exposed"]>=rules["repeat_people"])
        adequate = all(case[key] for key in ("predefined","independently_observed","landmark_matched"))
        gate = "below"
        if service and early and case["planned_window_months"]>=24:
            if not adequate:
                gate = "unresolved"
            elif cases>=rules["minimum_cases"] and ratio is not None:
                if exposed>=rules["risk_low"] and exposed<=rules["risk_high"] and ratio>=rules["repeat_rr"]:
                    gate = "passes" if (lo>1 and worst>=rules["repeat_rr"]
                                         and lower_e>=rules["risk_low"] and upper_e<=rules["risk_high"]) else "unresolved"
        summaries.append({"case": name, "earlier_exposed": case["exposed"], "minimum_two_courses": 2*case["exposed"],
                          "eligible_comparators": case["control"], "early_second_course_gate":early, "observed_months":case["planned_window_months"],
                          "appropriately_matched_prespecified_and_observed":adequate,
                          "later_E080_routine_people":case["e080_routine_completed"], "independent_E080_providers":case["e080_independent_sites"],
                          "E080_gate":service, "severe_exposed_cases":cases,
                          "severe_comparator_cases":sum(row["cumulative_cases"] for row in data["control"]),
                          "exposed_cumulative_risk": round(exposed,8), "comparator_cumulative_risk":round(control,8),
                          "exposed_lower_missing_bound":round(lower_e,8), "exposed_upper_missing_bound":round(upper_e,8),
                          "adjusted_rr": "" if ratio is None else round(ratio,6), "adjusted_rr_lower95":"" if lo is None else round(lo,6),
                          "adjusted_rr_upper95":"" if hi is None else round(hi,6), "worst_case_ratio_under_missingness":"" if worst is None else round(worst,6),
                          "repeat_harm_gate":gate})
    return summaries, observations


def binomial_case_probability(n, p, minimum):
    current = exp(n*log(1-p))
    total = current
    for j in range(1,minimum):
        current *= (n-j+1)/j*p/(1-p)
        total += current
    return 1-total


def power_grid():
    for p in (.001,.003,.005,.0075,.010,.020):
        for n in (1000,2500,4200,5000,10000):
            yield {"risk":p,"fully_observed_patients":n,"expected_cases":round(n*p,4),
                   "probability_at_least_ten_cases":round(binomial_case_probability(n,p,10),8)}
