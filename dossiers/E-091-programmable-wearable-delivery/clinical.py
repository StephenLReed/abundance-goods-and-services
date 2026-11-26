"""Clinical evidence contracts for fictional, normalized delivery fixtures."""

from math import exp, log


def evaluate_clinical(config, case, plan):
    rules = config["criteria"]
    routes = []
    for i in range(plan["agent_count"]):
        ratio = plan["mean_rate_ratio"][i]
        lower_rate = exp(log(ratio) - 1.6448536269514722 * plan["rate_log_se"][i])
        upper_rate = exp(log(ratio) + 1.6448536269514722 * plan["rate_log_se"][i])
        low, high = plan["clinical_exposure_interval"][i]
        low_window, high_window = plan["worst_profile_window_interval"][i]
        pk = (plan["exposure_bounds"][0] <= low <= high <= plan["exposure_bounds"][1]
              and plan["window_bounds"][0] <= low_window <= high_window <= plan["window_bounds"][1])
        risk = plan["serious_risk_upper"][i] < plan["approved_risk_max"][i]
        tail = plan["measured_poststop_tail_to_accepted_limit"][i]
        rate = "passes" if lower_rate >= rules["exposure_ratio"] else "below" if upper_rate < rules["exposure_ratio"] else "unresolved"
        routes.append({"case":case,"configuration":chr(65+i),"assumed_hydrophilic_agent":i==1 and plan["poor_passive_agent_validated"],
                       "within_wear_attributable_transition":plan["within_wear_transition_verified"],
                       "verified_sustained_mean_ratio":ratio,"lower95_sustained_ratio":round(lower_rate,7),
                       "upper95_sustained_ratio":round(upper_rate,7),"separation":rate,
                       "exposure_comparator_lower":low,"exposure_comparator_upper":high,
                       "worst_profile_window_lower":low_window,"worst_profile_window_upper":high_window,
                       "exposure_gate":pk,"poststop_tail_relative_to_validated_limit":tail,
                       "independent_tail_gate":plan["independent_stop_and_tail"] and tail<=1,
                       "serious_risk_difference_upper":plan["serious_risk_upper"][i],"risk_gate":risk})
    status = "passes"
    if not all(plan[k] for k in ("independent_site_and_indication","clinical_benefit_parity","ordinary_wear_and_adhesion","independent_stop_and_tail")):
        status = "below"
    elif plan["unsafe_restart_count"] or any(not (r["exposure_gate"] and r["risk_gate"] and r["independent_tail_gate"]) for r in routes):
        status = "below"
    geometry = (plan["site"]=="posterior_calf" and plan["both_sides"] and plan["area"]<=rules["area_cm2"]
                and plan["thickness"]<=rules["thickness_mm"])
    sustained = status
    if (not plan["within_wear_transition_verified"] or plan["h_supported"]<rules["hours"]
            or any(r["separation"]=="below" for r in routes)):
        sustained = "below"
    elif sustained=="passes" and any(r["separation"]=="unresolved" for r in routes):
        sustained = "unresolved"
    same_platform = geometry and plan["same_controller_and_interface"]
    matched_pair = same_platform and plan["agent_count"]==2 and plan["poor_passive_agent_validated"]
    return routes, {"case":case,"site":plan["site"],"area_cm2":plan["area"],"thickness_mm":plan["thickness"],
                    "matched_calf_geometry":geometry,"intact_skin":not plan["breaches_skin"],
                    "independent_clinical_base":status,"sustained_adjustable":sustained,
                    "matched_platform":same_platform,"matched_pair_including_poor_passive_agent":matched_pair,
                    "approved_configurations":plan["approved_configurations"],"measured_supported_hours":plan["h_supported"],
                    "observed_unsafe_restarts":plan["unsafe_restart_count"]}
