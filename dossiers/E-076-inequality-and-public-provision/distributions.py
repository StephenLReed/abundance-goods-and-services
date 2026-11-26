"""Endpoint summaries, guarded wealth adjudication and standardized service receipt."""

from functools import cache
from math import exp, inf, isfinite
from random import Random
from statistics import NormalDist, mean


def inherited(spec):
    result = {}
    for name, details in spec.items():
        result[name] = {**result.get(details.get("inherit"), {}), **details}
    return result


def gini(sorted_values):
    n = len(sorted_values)
    return sum((2*i-n-1)*value for i,value in enumerate(sorted_values,1))/(n*sum(sorted_values))


def quantile(values, target):
    return values[round((len(values)-1)*target)]


def weighted_middle(entries):
    threshold = sum(w for _,w in entries)/2
    done = 0
    for value, weight in sorted(entries):
        done += weight
        if done >= threshold:
            return value
    raise ValueError("Expected positive weights")


@cache
def base_income(g, target, n):
    normal = NormalDist()
    sigma = (2**.5)*normal.inv_cdf((1+g)/2)
    values = [exp(sigma*normal.inv_cdf((i+.5)/n)) for i in range(n)]
    denominator = quantile(values,.10)
    return tuple(v*target/denominator for v in values)


def income_summary(references, modifiers, stipend, delivery, bottom_cut=1.0):
    n = len(references)
    access_rng = Random(76288)
    adjusted = []
    for i,v in enumerate(references):
        band = i*5//n
        factor = modifiers[band]*(bottom_cut if band==0 else 1)
        adjusted.append(v*factor + stipend*(access_rng.random()<delivery))
    adjusted.sort()
    return gini(adjusted), quantile(adjusted,.10)


def solve_income(config, plan, baselines):
    modifiers = config["income_fixture_quintile_factors"][plan["income_case"]]
    reference = config["reference"]
    delivery = config["public"]["household_cash_delivery"]
    max_gini = mean(reference["income_gini"])-.020-plan["target_gini_margin"]
    min_p10 = mean(reference["income_p10_2025_dollars"])*reference["source_to_2026"]*plan["target_p10_floor_multiple"]
    low, high = 0, 20000
    while high-low>100:
        amount = ((high+low)//200)*100
        g, cutoff = income_summary(baselines,modifiers,amount,delivery)
        if g<=max_gini and cutoff>=min_p10:
            high=amount
        else:
            low=amount
    return high


def incomes(case, details, config, cash):
    reference = config["reference"]
    dollars = reference["source_to_2026"]
    rows = []
    for i,year in enumerate((2024,2025,2035,2036)):
        source = i % 2
        if year<2035:
            value, percentile = reference["income_gini"][source],reference["income_p10_2025_dollars"][source]*dollars
        else:
            original = base_income(reference["income_gini"][source],reference["income_p10_2025_dollars"][source]*dollars,8000)
            factors = config["income_fixture_quintile_factors"][details["income_case"]]
            value,percentile = income_summary(original,factors,cash,config["public"]["household_cash_delivery"],
                                              details.get("bottom_income_multiplier",1.0))
        rows.append({"case":case,"year":year,"gini_cash_after_tax":round(value,7),"p10_real_cash_2026":round(percentile,2),
                     "series":"household_money_income_asec_compatible_design_vintage"})
    initial_gini, final_gini = (mean(r["gini_cash_after_tax"] for r in group) for group in (rows[:2],rows[2:]))
    p10_start, p10_end = (mean(r["p10_real_cash_2026"] for r in group) for group in (rows[:2],rows[2:]))
    reduction = initial_gini-final_gini
    error = details.get("gini_reduction_uncertainty",0)
    lower, upper = reduction-error, reduction+error
    gate = "below" if upper<.020 or p10_end<p10_start else "passes" if lower>=.020 else "unresolved"
    meta = {"income_initial_gini":round(initial_gini,7),"income_final_gini":round(final_gini,7),
            "gini_reduction":round(reduction,7),"gini_reduction_lower":round(lower,7),"gini_reduction_upper":round(upper,7),
            "income_p10_initial":round(p10_start,2),"income_p10_final":round(p10_end,2),"income_gate":gate,
            "annual_cash_per_delivered_household":cash}
    return meta,rows


def wealth(case, details, reference):
    offsets = (-.0019,-.0009,.0004,.0011,-.0009,.0003,.0006,.0013)
    rows = []
    for endpoint in (0,1):
        start = 2024 if endpoint==0 else 2035
        top = reference["top_wealth_share"] if endpoint==0 else details["wealth_top"]
        show_bottom = endpoint==0 or details.get("bottom_wealth_observed",True)
        bottom = reference["bottom_wealth_share"] if endpoint==0 else details["wealth_bottom"]
        total_index = 1 if endpoint==0 else 1+details["wealth_total_growth"]
        for i,adjustment in enumerate(offsets):
            rows.append({"case":case,"quarter":f"{start+i//4}Q{1+i%4}",
                         "top_ten_share":round(top+adjustment,7),
                         "bottom_half_share":round(bottom-.15*adjustment,7) if show_bottom else "",
                         "total_real_net_wealth_ratio_to_initial_anchor":round(total_index+1.5*adjustment,6),
                         "series":"dfa_compatible_design_vintage"})
    top0,top1 = (mean(r["top_ten_share"] for r in group) for group in (rows[:8],rows[8:]))
    low0 = mean(r["bottom_half_share"] for r in rows[:8])
    low1 = mean(r["bottom_half_share"] for r in rows[8:]) if details.get("bottom_wealth_observed",True) else None
    comparable_microdata = details.get("guard_microdata",reference["guard_wealth_microdata_comparable"])
    p25 = details.get("real_wealth_p25") if comparable_microdata else None
    if low1 is not None and low1>=low0:
        guard, source = "passes","bottom_half_share"
    elif p25 is not None and p25>=reference["real_wealth_p25_2026"]:
        guard, source = "passes","comparable_wealth_p25"
    elif p25 is not None and low1 is not None:
        guard, source = "below","both_guards_observed"
    else:
        guard, source = "unresolved","incomplete_guard_evidence"
    top_decline = round(top0-top1,7)
    gate = "below" if top_decline<.020 else guard
    return {
        "wealth_top_initial":round(top0,7),"wealth_top_final":round(top1,7),"wealth_top_share_reduction":top_decline,
        "wealth_bottom_initial":round(low0,7),"wealth_bottom_final":round(low1,7) if low1 is not None else "",
        "wealth_total_real_change":details["wealth_total_growth"],
        "wealth_later_top_real_value_change":round(top1/top0*(1+details["wealth_total_growth"])-1,7),
        "wealth_bottom_guard":guard,"wealth_guard_source":source,"wealth_real_p25_if_comparable":p25,
        "wealth_gate":gate,
    },rows


def service_fixture(count, categories):
    rng = Random(76773)
    for i in range(count):
        weight = rng.uniform(.68,1.37)
        tier = rng.choice(("less_costly","middle_cost","high_cost"))
        geo_factor = {"less_costly":.87,"middle_cost":1.0,"high_cost":1.22}[tier]
        people = rng.choice((1,1,2,3,4,5))
        cost = (14000+4500*people+rng.uniform(0,7900))*geo_factor if rng.random()>.021 else 0
        new_outcome = [rng.random() for _ in categories]
        existing = [rng.random()<v["baseline_receipt"] for v in categories.values()]
        yield tier,weight,cost,existing,new_outcome,rng.random(),rng.random()


def services(name, details, config, sample):
    spec = config["services"]
    frame = config["standardized_bottom_households"]
    denominator = sum(hh[1] for hh in sample)
    gains = relief = old_reach = new_reach = observed_diff = unknown_weight = zero_weight = eligible = 0.0
    usable_category = [0.0]*len(spec)
    realized_category_value = [0.0]*len(spec)
    observed_cost_effects, all_cost_effects = [], []
    for tier,weight,bill,old,draws,missing_rank,coverage_rank in sample:
        joins = missing_rank >= details.get("unknown_services",0)
        capacity = coverage_rank < details.get("delivered_capacity",1)
        housing_multiplier = details.get("private_housing_cost_multiplier",1) if tier=="high_cost" else 1
        category_bills = [bill*v["cost_share"] * (housing_multiplier if key=="housing" else 1)
                          for key,v in spec.items()]
        bill = sum(category_bills)
        served = [
            capacity and x<share for x,share in zip(draws,details["service_reach"],strict=True)
        ]
        values = [
            category_bill*depth if opened else 0
            for category_bill,depth,opened in zip(category_bills,details["depth"],served,strict=True)
        ]
        new = [a or b for a,b in zip(old,served,strict=True)]
        diff = int(any(new))-int(any(old))
        delta = sum(values)
        old_reach += any(old)*weight
        new_reach += any(new)*weight
        gains += any(b and not a for a,b in zip(old,served,strict=True))*weight
        zero_weight += (bill==0)*weight
        rate = delta/bill if bill>0 else 0
        all_cost_effects.append((rate,weight))
        eligible += any(served)*weight
        for i,v in enumerate(values):
            usable_category[i]+=served[i]*weight
            realized_category_value[i]+=v*weight
        relief += delta*weight
        if joins:
            observed_diff += diff*weight
            observed_cost_effects.append((rate,weight))
        else:
            unknown_weight += weight

    scale = frame/denominator
    reach_margin = (new_reach-old_reach)/denominator
    lo_reach = (observed_diff-unknown_weight)/denominator
    hi_reach = (observed_diff+unknown_weight)/denominator
    lo_cost = weighted_middle([*observed_cost_effects,(-inf,unknown_weight)])
    hi_cost = weighted_middle([*observed_cost_effects,(1,unknown_weight)])
    funded = details.get("funded_and_enacted",True)
    if not funded:
        gate = "below"
    elif lo_reach>=.05 or lo_cost>=.10:
        gate = "passes"
    elif hi_reach<.05 and hi_cost<.10:
        gate = "below"
    else:
        gate = "unresolved"
    outputs = {
        "old_rules_households_receiving_any_share":round(old_reach/denominator,7),
        "new_rules_households_receiving_any_share":round(new_reach/denominator,7),
        "model_reach_increase":round(reach_margin,7),
        "reach_increase_lower":round(lo_reach,7),"reach_increase_upper":round(hi_reach,7),
        "new_service_type_households_deduplicated":round(gains*scale),
        "households_with_expansion_service":round(eligible*scale),
        "initial_zero_budget_households":round(zero_weight*scale),"model_median_cost_reduction":round(weighted_middle(all_cost_effects),7),
        "median_reduction_lower":round(lo_cost,7) if isfinite(lo_cost) else "-inf",
        "median_reduction_upper":round(hi_cost,7),
        "matched_annual_total_cost_reduction":round(relief*scale),
        "enacted_funded_service_expansion":funded,"service_gate":gate,
    }
    category = [{"case":name,"essential_service":kind,"households_receiving_new_support":round(users*scale),
                 "annual_cost_reduction_at_verified_use":round(value*scale)}
                for kind,users,value in zip(spec,usable_category,realized_category_value,strict=True)]
    return outputs,category
