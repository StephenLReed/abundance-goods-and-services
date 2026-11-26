"""Deterministic performance and timestamp fixtures for E-090."""

from math import comb, sqrt
from random import Random


def wilson(successes, total):
    z = 1.6448536269514722
    rate = successes / total
    a = z ** 2 / total
    center = (rate + a / 2) / (1 + a)
    step = z * sqrt((rate * (1 - rate) + a / 4) / total) / (1 + a)
    return max(0, center - step), min(1, center + step)


def assay_rows(config, name, plan):
    counts = {**config["strong_counts"], **plan.get("replace_counts", {})}
    for check, (floor, strict) in config["assay_checks"].items():
        if (check.startswith("lactate") and plan["channels"] < 3
                or check.startswith("ketone") and plan["channels"] < 2):
            continue
        positive, total = counts[check]
        low, high = wilson(positive, total)
        passed = low > floor if strict else low >= floor
        result = "passes" if passed else "below" if high < floor else "unresolved"
        yield {"case": name, "check": check, "independent_equivalent_successes": positive, "independent_equivalent_n": total,
               "one_sided_lower95":round(low,7),"one_sided_upper95":round(high,7),"required_lower":floor,"evidence":result}


def masked_minutes(start, length, span):
    length = min(length, span - start)
    return ((1 << length) - 1) << start


def distributed_loss(rng, minutes, span, high_motion):
    lost = 0
    for day in range(7):
        day_minutes = minutes // 7 + int(day < minutes % 7)
        if day_minutes:
            slot = day * 1440 + rng.randrange(405, 850) if high_motion else day * 1440 + rng.randrange(1080)
            lost |= masked_minutes(slot, day_minutes, span)
    return lost


def wearer_intervals(config, name, plan):
    span = config["thresholds"]["wear_minutes"]
    required = config["thresholds"]["joint_fraction"]
    for i in range(96):
        rng = Random(438391 + i)
        side = "left" if i % 2 else "right"
        context = ("ordinary", "active", "compression", "sweat")[i // 2 % 4]
        end = int(span * plan["minimum_intended_days"] / 7)
        if i % 29 == 0:
            end = min(end, span - 2205)
        dropout = ~((1 << end) - 1) & ((1 << span) - 1)
        common = (distributed_loss(rng,plan["common_loss_minutes"] + rng.randrange(0,75),span,False) | dropout)
        masks = []
        for channel in range(plan["channels"]):
            idle = plan["channel_loss_minutes"][channel] + rng.randrange(-60,61)
            activity = plan["motion_loss_minutes"][channel] if context != "ordinary" else 18
            masks.append(common | distributed_loss(rng,idle,span,False) | distributed_loss(rng,activity,span,True))
        jointly_unusable = 0
        for lost in masks:
            jointly_unusable |= lost
        joint = 1 - jointly_unusable.bit_count() / span
        elapsed = plan["display_delay"] + plan["physiological_lag"] + plan["processing_delay"] + int(context=="compression")
        valid_on_change = plan["direct_validity_at_changes"] and elapsed <= config["thresholds"]["max_elapsed_minutes"]
        yield {"case":name,"wear":i+1,"side":side,"context":context,"intent_minutes":span,"observed_wear_minutes":end,
               "channel_1_valid_minutes":span-masks[0].bit_count(),"channel_2_valid_minutes":span-masks[1].bit_count() if len(masks)>1 else "",
               "channel_3_valid_minutes":span-masks[2].bit_count() if len(masks)>2 else "",
               "simultaneous_minutes":span-jointly_unusable.bit_count(),"simultaneous_fraction":round(joint,7),
               "physiological_lag_minutes":plan["physiological_lag"],"device_processing_minutes":plan["processing_delay"],
               "display_delay_minutes":plan["display_delay"],"valid_output_after_reference_change_minutes":elapsed if plan["direct_validity_at_changes"] else "",
               "wear_passes":end==span and joint>=required and valid_on_change}


def analyze_clinical(config, name, plan, assay, wearers):
    limits = config["thresholds"]
    accuracy = {r["evidence"] for r in assay}
    extremes = plan["extreme_glucose_pairs"]
    if plan["channels"] >= 2:
        extremes += plan["extreme_ketone_pairs"]
    if plan["channels"] == 3:
        extremes += plan["extreme_lactate_pairs"]
    trend = all(a / b <= .01 for a,b in (plan["glucose_inverted_rise"],plan["glucose_inverted_fall"]))
    clinical_agreement = plan["channels"]<2 or plan["ketone_agreement_and_trends"]
    technical_status = "passes"
    if "below" in accuracy or extremes or not trend or not clinical_agreement:
        technical_status = "below"
    elif "unresolved" in accuracy or not plan["independent"] or not plan["holdout_frozen"]:
        technical_status = "unresolved"
    if not all(plan[x] for x in ("population_scope", "range_and_interference","independent_clinical_safety","ordinary_adherence_sensitivity")):
        technical_status = "below"
    full = [r for r in wearers if r["observed_wear_minutes"]==limits["wear_minutes"]]
    completed = [r for r in wearers if r["wear_passes"]]
    # An explicit planning recruitment floor excludes cherry-picked full-wear cohorts.
    ordinary_success = len(completed) / len(wearers)
    dense_wear = ordinary_success >= .75 and all(any(r["context"]==ctx and r["side"]==side for r in completed)
                   for ctx in ("ordinary","active","compression","sweat") for side in ("left","right"))
    target_geometry = (plan["site"]=="posterior_calf" and plan["both_legs"] and plan["area"]<=limits["area_cm2"]
                       and plan["thickness"]<=limits["thickness_mm"])
    return {"case": name,"site":plan["site"],"channels":plan["channels"],"area_cm2":plan["area"],"thickness_mm":plan["thickness"],
            "intact_skin":not plan["skin_breach"],"target_geometry":target_geometry,"external_assay_evidence":technical_status,
            "ordinary_intended_wear_starts":len(wearers),"full_7_day_wears":len(full),"joint_and_timely_qualified":len(completed),
            "ordinary_wear_pass_fraction":round(ordinary_success,6),"wear_evidence":dense_wear,
            "clinician_directed_spot_complement":plan.get("spot_measurements",False) and plan.get("triggered_clinical_use",False),
            "authorization_year":plan["authorization_year"],"lawful_scope":plan["lawful_scope"],
            "lawful_at_2036_for_all_claims":plan["lawful_scope"] and plan["authorization_year"]<=2036}


def upper_exact(observed, total):
    """Find the one-sided exact binomial upper confidence bound by tail inversion."""
    if observed == total:
        return 1
    low, high = 0.0, 1.0
    for _ in range(52):
        test = (low + high) / 2
        cdf = sum(comb(total,k) * test**k * (1-test)**(total-k) for k in range(observed+1))
        if cdf > .05:
            low = test
        else:
            high = test
    return (low + high) / 2


def pregnancy(config):
    premise = config["pregnancy"]
    base = premise["illustrative_prevalence"]
    for name, (found,total,false,negatives,prospective,calf) in premise["cases"].items():
        sensitivity_lower = 1-upper_exact(total-found,total)
        false_upper = upper_exact(false,negatives) if negatives else 1
        pass_gate = prospective and sensitivity_lower>=.8 and false_upper<=.01
        sensitivity = found/total
        false_rate = false/negatives if negatives else None
        conservative_ppv = base*sensitivity_lower/(base*sensitivity_lower+(1-base)*false_upper)
        yield {"case":name,"prospective":prospective,"calf_scope":calf,"timely_positive_episodes":found,"confirmed_positive_episodes":total,
               "false_alerts":false,"verified_negative_cycles":negatives,"timely_sensitivity":round(sensitivity,6),
               "observed_false_alert_rate":"" if false_rate is None else round(false_rate,6),"timely_sensitivity_lower95":round(sensitivity_lower,6),
               "false_alert_upper95":round(false_upper,6),"passes_any_mode":pass_gate,"passes_calf_specific":pass_gate and calf,
               "conservative_ppv_at_2pct":round(conservative_ppv,6)}
