"""Evaluate synthetic clinical evidence and consent fixtures without live actuation."""

from math import exp, floor, log, log1p, sqrt
from random import Random


def disposition(event):
    """Classify abstract authorizations already adjudicated by competent authorities."""
    mode = event["mode"]
    if mode == "advice":
        return "advice_only"
    if event["explicit_decline"] or event["withdrawn"]:
        return "honor_refusal_and_offer_help"
    if mode == "maintenance":
        return "existing_maintenance_scope"
    if mode == "scope_change":
        clinician = not event["relevant_prescription_change"] or event["clinical_change_approved"]
        if event["network"] and event["trace_available"] and event["patient_approved"] and event["confirmation_current"] and clinician:
            return "record_newly_confirmed_scope"
        return "hold_and_request_or_refer"
    if mode != "emergency":
        raise ValueError(f"Unknown synthetic mode {mode}")
    link = event["network"] or event["qualified_local_mode"] and event["local_authority_current"]
    needed = ("current_advance","advance_scope_match","independent_danger_corroborated",
              "incapacity_affirmatively_established","signal_current","trace_available",
              "within_response_budget","actuator_ready")
    if event["duplicate_event"]:
        return "suppress_duplicate_and_route_help"
    if link and all(event[flag] for flag in needed):
        return "in_scope_emergency_candidate"
    return "hold_and_route_human_help"


def authority_cases(settings):
    for name, modifications in settings["authority_cases"].items():
        event = {**settings["authority_base"],**modifications}
        yield {"case":name,**event,"synthetic_disposition":disposition(event)}


def binomial_upper(observed, total):
    """Exact binomial upper bound, using a stable short lower-tail recurrence."""
    if not 0<=observed<=total or total<1:
        raise ValueError("Counts must lie within the observed denominator.")
    if observed == total:
        return 1
    low,high = 0.0,1.0
    for _ in range(50):
        rate = (low+high)/2
        count_probability = exp(total*log1p(-rate))
        cumulative = count_probability
        for j in range(1,observed+1):
            count_probability *= ((total-j+1)/j)*(rate/(1-rate))
            cumulative += count_probability
        if cumulative > .05:
            low = rate
        else:
            high = rate
    return (low+high)/2


def trial_cases(settings):
    thresholds = settings["thresholds"]
    for name, modifications in settings["trial_cases"].items():
        trial = {**settings["trial_base"],**modifications}
        active,control = trial["intervention_events"],trial["alert_events"]
        ratio = (active/trial["intervention_person_years"])/(control/trial["alert_person_years"])
        margin = 1.95996398454*sqrt(trial["recurrent_variance_factor"]*(1/active+1/control))
        lo,hi = exp(log(ratio)-margin),exp(log(ratio)+margin)
        clinical = all(trial[key] for key in ("independent_endpoint","matched_population","includes_intended_cohort","same_product_or_bridge"))
        if not clinical:
            benefit = "unresolved"
        elif ratio>1-thresholds["relative_reduction"]:
            benefit = "below"
        else:
            benefit = "passes" if hi<1 else "unresolved"
        effective = floor(trial["observed_wearer_days"]/trial["day_dependence_factor"])
        known = trial["false_action_days"]
        worst = known+trial["unclassified_potential_action_days"]
        known_bound = binomial_upper(known,effective)
        conservative_bound = binomial_upper(worst,effective)
        limit = thresholds["max_false_days_rate"]
        false_days_per_observed_day = known/trial["observed_wearer_days"]
        error = "below" if false_days_per_observed_day>=limit else "passes" if conservative_bound<limit else "unresolved"
        timing = trial["verified_timing"]
        harm = trial["independent_harm_review_pass"]
        if not timing or not harm or "below" in (benefit,error):
            combined = "below"
        else:
            combined = "unresolved" if "unresolved" in (benefit,error) else "passes"
        yield {"case":name,**trial,"rate_ratio":round(ratio,7),"ci95_low":round(lo,7),"ci95_high":round(hi,7),
               "benefit_gate":benefit,"unobserved_intended_days":trial["intended_observability_days"]-trial["observed_wearer_days"],
               "conservative_independent_equivalent_days":effective,
               "false_action_count_rate":round(trial["false_actions_total"]/trial["observed_wearer_days"],9),
               "false_day_point_rate":round(false_days_per_observed_day,9),
               "known_false_day_upper95":round(known_bound,9),"conservative_false_day_upper95":round(conservative_bound,9),
               "false_action_gate":error,"trial_gate":combined}


def enrollment(config, plan, count):
    regions = config["rollout"]["regions"]
    intended_days = config["thresholds"]["minimum_days"]
    for index in range(count):
        rng = Random(921951+index)
        division = regions[index % plan["division_count"]]
        enrolled = rng.random()<plan["eligible_and_accepts"]
        verified_month = (enrolled and rng.random()<plan["monthly_completion"] and plan["has_verified_fields"]
                          and plan["ordinary"] and plan["clinical_in_scope"])
        available = intended_days if verified_month else rng.randrange(intended_days) if enrolled else 0
        loss = round(available*plan["outage_days"])
        reported = available-loss
        yield division,enrolled,verified_month,available,reported


def solve_invites(config, plan):
    target = config["thresholds"]["depicted_users"]
    completed = 0
    for index, (_,_,valid,_,_) in enumerate(enrollment(config,plan,2*target),1):
        completed += valid
        if completed==target:
            return index
    raise ValueError("Proposed adoption funnel cannot reach the depicted target")
