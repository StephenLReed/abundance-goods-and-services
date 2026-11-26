"""Independent fixtures for site-accredited clinical use and the full transfer clock."""

from collections import Counter
from math import ceil, inf, isfinite, sqrt
from random import Random


def inherit(cases, initial):
    resolved = {}
    for name, options in cases.items():
        properties = options.copy()
        base = resolved[properties.pop("inherit")] if "inherit" in properties else initial
        resolved[name] = {**base, **properties}
    return resolved


def eligible_groups(counter, item_count, floor, proportional):
    limit = max(floor,ceil(item_count*proportional))
    return [group for group,count in counter.items() if count>=limit]


def margin(comparison):
    n, new_count, ordinary_count, limit = comparison
    p, q = new_count/n, ordinary_count/n
    d = p-q
    se = sqrt(1.10*(p*(1-p)+q*(1-q))/n)
    radius = 1.6448536269514722*se
    gate = "passes" if d+radius<limit else "below" if d-radius>=limit else "unresolved"
    return round(d+radius,7), gate


def docks(config):
    cohort_rows, summaries = [], []
    for name, plan in inherit(config["dock_cases"],config["dock_base"]).items():
        limits=config["criteria"]
        separate_adverse, separate_status = margin(plan["other_adverse"]) if "other_adverse" in plan else ("","passes")
        bound, endpoint = margin(plan["trial"])
        health = "below" if "below" in (endpoint,separate_status) else "unresolved" if "unresolved" in (endpoint,separate_status) or not plan["followup_independent"] else "passes"
        operators, markets = Counter(), Counter()
        for attempts, fraction, parent, market in plan["observations"]:
            complete=round(attempts*fraction)
            operators[parent]+=complete
            markets[market]+=complete
            cohort_rows.append({"case":name,"clinical_modality":plan["modality"],"operating_parent":parent,"market":market,
                                "started":attempts,"completed":complete,"defined_setting":plan["setting"]})
        completed=sum(markets.values())
        actual_ops=eligible_groups(operators,completed,1,limits["scope_share"])
        actual_markets=eligible_groups(markets,completed,1,limits["scope_share"])
        volume=completed>=limits["dock_completed"] and min(len(actual_ops),len(actual_markets))>=2
        approved=volume and plan["approved"]
        residential=plan["occupied"] and plan["protective_passage"] and plan["moves_between_sites"]
        qualified=health if approved and residential and plan["setting"] in {"ground","roof"} else "below"
        roof=qualified if plan["setting"]=="roof" else "below"
        summaries.append({"case":name,"modality":plan["modality"],"setting":plan["setting"],"completed":completed,
                          "scored_independent_operators":len(actual_ops),"qualified_markets":"|".join(actual_markets),"matched_clinical_evidence":health,
                          "utility_or_infection_excess_upper95":bound,"separate_adverse_excess_upper95":separate_adverse,
                          "lawful_and_volume":approved,"physically_residential":residential,"residential_any_level":qualified,
                          "residential_roof":roof,"qualifying_major_surgery":roof=="passes" and plan["major"] and plan["major_scope_evidence"],
                          "campus_or_fixed":plan["setting"]=="campus" and approved and health=="passes"})
    return summaries, cohort_rows


def positive_jitter(rng, center):
    return center*max(.30,rng.gauss(1,.22))


def transfer_receipts(config,name,plan):
    scope=config["criteria"]
    for route_no,(attempts, operator, market, min_miles, max_miles) in enumerate(plan["routes"]):
        for index in range(attempts):
            rng=Random(816259+route_no*100000+index)
            day=1+index%365
            weather_day=Random(21029+day+365*route_no).random() < plan["weather_day_fraction"]
            distance=rng.uniform(min_miles,max_miles)
            eligible=scope["distance_min"]<=distance<=scope["distance_max"]
            air_intended=plan["mode"]=="evtol"
            disrupted=air_intended and ((weather_day and rng.random()<plan["weather_cancellation"])
                                        or rng.random()<plan["operational_cancellation"])
            flew=air_intended and not disrupted
            patient_onboard=flew and not plan["crew_only"]
            receives=rng.random()>=plan["handoff_failure"] and not plan["crew_only"]
            ready=positive_jitter(rng,plan["dispatch"])
            access=positive_jitter(rng,plan["connector_departure"])
            loading=positive_jitter(rng,plan["loading"])
            terminal=positive_jitter(rng,plan["terminal_flight"] if flew else 0)
            travel=distance*plan["route_allowance"]*60/plan["cruise_mph"] if flew else distance*plan["road_allowance"]*60/plan["road_mph"]
            connector=positive_jitter(rng,plan["connector_receiving"])
            handoff=positive_jitter(rng,plan["handoff"])
            fallback=positive_jitter(rng,plan["fallback_requeue"]) if disrupted else 0
            elapsed=ready+access+loading+terminal+travel+connector+handoff+fallback
            yield {"case":name,"intended_episode":f"{route_no+1}-{index+1}","start_clock":"ems_dispatch" if plan["service"]=="urgent" else "ready_at_home",
                   "market":market,"operating_parent":operator,"planning_day":day,"weather_limitation":weather_day,
                   "straight_line_miles":round(distance,6),"distance_eligible":eligible,"realized_mode":"evtol" if flew else "ground",
                   "actual_passenger_air":patient_onboard,"airborne_cruise_minutes":round(travel,6) if flew else "",
                   "crew_for_air":("onboard_pilot" if plan["pilot_onboard"] else "no_onboard_pilot") if flew else "",
                   "wait_dispatch_minutes":round(ready,6),"origin_connector":round(access,6),"patient_loading":round(loading,6),
                   "terminal_flight_minutes":round(terminal,6),"line_travel_minutes":round(travel,6),"destination_connector":round(connector,6),
                   "handoff_minutes":round(handoff,6),"fallback_wait_minutes":round(fallback,6),
                   "ground_fallback":disrupted,"accepted_clinical_handoff":receives,
                   "elapsed_to_care_minutes":round(elapsed,6) if receives else ""}


def quantile(values, q):
    return sorted(values)[ceil(q*len(values))-1] if values else inf


def transfers(config):
    scope=config["criteria"]
    aggregate, records, frequencies, groups = [], [], [], []
    for name, plan in inherit(config["transfers"],config["transfer_base"]).items():
        trips=list(transfer_receipts(config,name,plan))
        samples={r["intended_episode"]:r for r in trips if int(r["intended_episode"].split("-")[1]) in (1,2,3,91,182)}
        for criterion in ("ground_fallback","distance_eligible","accepted_clinical_handoff"):
            for value in (True,False):
                example=next((r for r in trips if r[criterion]==value),None)
                if example is not None:
                    samples[example["intended_episode"]]=example
        records.extend(samples.values())
        eligible=[r for r in trips if r["distance_eligible"]]
        elapsed=[r["elapsed_to_care_minutes"] if r["accepted_clinical_handoff"] else inf for r in eligible]
        for boundary in (20,30,40,50,60,75,90,120):
            frequencies.append({"case":name,"threshold_minutes":boundary,"eligible_starts":len(eligible),
                                "accepted_care_by_threshold":sum(t<=boundary for t in elapsed),
                                "late_or_unaccepted":sum(t>boundary for t in elapsed)})
        median, tail = quantile(elapsed,.5), quantile(elapsed,.9)
        box = [r for r in eligible if r["accepted_clinical_handoff"] and (r["actual_passenger_air"] if plan["mode"]=="evtol" else True)]
        market=Counter(r["market"] for r in box)
        operator=Counter(r["operating_parent"] for r in box)
        floor=scope["per_operator_and_market_trips"]
        expected=scope["scope_share"]
        m=eligible_groups(market,len(box),floor,expected)
        o=eligible_groups(operator,len(box),floor,expected)
        for role,counts,qualified in (("market",market,m),("operating_parent",operator,o)):
            for key,count in counts.items():
                groups.append({"case":name,"scope":role,"group":key,"completed_qualifying_trips":count,
                               "share_of_completed":round(count/len(box),7),"qualifies":key in qualified})
        within=median<=scope["median_minutes"] and tail<=scope["p90_minutes"]
        lawful=(plan["approved"] and plan["receiving_team_ready"] and plan["safe_acuity_and_staff"]
                and (plan["pilot_onboard"] or plan["pilotless_authorized"]))
        passes=len(box)>=scope["transfer_completed"] and len(m)>=2 and len(o)>=2 and within and lawful
        aggregate.append({"case":name,"service":plan["service"],"intended_mode":plan["mode"],"total_planned_attempts":len(trips),
                          "distance_eligible_intended_starts":len(eligible),"actual_passenger_air_completed":sum(r["actual_passenger_air"] and r["accepted_clinical_handoff"] for r in eligible),
                          "mode_qualifying_completed":len(box),"actual_ground_fallback":sum(r["ground_fallback"] for r in eligible),
                          "no_accepted_handoff":sum(not r["accepted_clinical_handoff"] for r in eligible),
                          "eligible_operator_parents":len(o),"eligible_markets":"|".join(m),"lawful_and_staffed_scope":lawful,
                          "median_all_starts":round(median,5) if isfinite(median) else "over_threshold",
                          "p90_all_starts":round(tail,5) if isfinite(tail) else "over_threshold",
                          "share_over_60":round(sum(v>60 for v in elapsed)/len(elapsed),6) if elapsed else "",
                          "median_cruise_only":round(quantile([r["airborne_cruise_minutes"] for r in box if r["actual_passenger_air"]],.5),5)
                                if any(r["actual_passenger_air"] for r in box) else "",
                          "both_time_gates":within,"full_gate":passes,"median_20_sensitivity":passes and median<=scope["faster_median"],
                          "pilotless_sensitivity":passes and plan["mode"]=="evtol" and not plan["pilot_onboard"]})
    return aggregate, records, frequencies, groups
