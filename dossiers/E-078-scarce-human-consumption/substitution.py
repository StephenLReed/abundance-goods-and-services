"""Frozen-price paired baskets with linked quantity and independent motive evidence."""

from math import exp, sqrt
from random import Random
from statistics import mean, variance


def inherit(scenarios):
    expanded = {}
    for name, plan in scenarios.items():
        expanded[name] = {**expanded.get(plan.get("inherit"),{}),**plan}
    return expanded


def poisson(rng, average):
    remainder = exp(-average)
    product = rng.random()
    count = 0
    while product > remainder:
        count += 1
        product *= rng.random()
    return count


def consumer_units(config):
    """Generate weighted original consumer units, including units with zero spend."""
    rng = Random(78116)
    for i in range(config["fixture_consumer_units"]):
        weight = rng.uniform(.68,1.36)
        income = rng.choices(("lower","middle","upper"),(.28,.49,.23))[0]
        demand = {"lower":.69,"middle":.97,"upper":1.33}[income] * rng.uniform(.85,1.18)
        rows=[]
        for market in config["sets"].values():
            original = [poisson(rng,market[f"baseline_{kind}"]*demand) for kind in ("human","scalable","free")]
            draws = [rng.random() for _ in range(7)]
            rows.append((original,draws))
        yield i+1,weight,income,rows


def units(original,draws,plan,slot):
    h,s,f = original
    switch_factor = plan.get("locked_switch_factor",1)
    switch = s+f>0 and draws[0]<plan["substitution_rate"][slot]*switch_factor
    added_h = int(draws[1]<plan["added_human"][slot])
    added_s = int(draws[2]<plan["added_scalable"][slot])
    added_f = int(draws[3]<plan.get("extra_free",[0,0,0])[slot])
    end = (h+switch+added_h,s+added_s-(switch and s>0),f+added_f-(switch and s==0))
    known0 = h if draws[4]>=.018 else 0
    known1 = end[0] if draws[5]>=plan.get("new_unknown_provenance",.021) else 0
    linked = draws[6]<plan.get("linked_fraction",1.0)
    return end,known0,known1,linked


def visibility_effect(plan):
    if not plan.get("status_evidence",True):
        return 0,None,None,None,"unresolved"
    control, treatment = Random(78811), Random(78812)
    n = 1900
    private = [int(control.random()<.36) for _ in range(n)]
    visible = [int(treatment.random()<.36+plan["status_choice_effect"]) for _ in range(n)]
    effect=mean(visible)-mean(private)
    uncertainty=1.96*sqrt((variance(private)+variance(visible))/n)
    low,high=effect-uncertainty,effect+uncertainty
    decision="passes" if effect>=.05 and low>0 else "below" if high<.05 else "unresolved"
    return n,effect,low,high,decision


def calculate(spec, plan, sample, *, produce_details=True):
    weight_sum = sum(item[1] for item in sample)
    frozen = [[0,0],[0,0]]
    optimistic = [[0,0],[0,0]]
    verified_only = [[0,0],[0,0]]
    visible = [0,0]
    participation0=participation1=confirmed_participation0=confirmed_participation1=0
    market_rows=[]
    for slot,(market,definition) in enumerate(spec.items()):
        ref_h=definition["reference_human"]
        ref_s=definition["reference_scalable"]
        sw=definition["basket_weight"]
        earlier_h=earlier_s=earlier_f=later_h=later_s=later_f=0
        known_start=known_end=possible_start=possible_end=0
        observed_gain=linked_universe=missing_potential=observed_switch_numerator=optimistic_switch=adverse_switch=0
        for _,weight,_,slices in sample:
            (h,s,f),draws=slices[slot]
            (h1,s1,f1),kh0,kh1,linked=units((h,s,f),draws,plan,slot)
            earlier_h+=h*weight
            earlier_s+=s*weight
            earlier_f+=f*weight
            later_h+=h1*weight
            later_s+=s1*weight
            later_f+=f1*weight
            known_start+=kh0*weight
            known_end+=kh1*weight
            possible_start+=h*weight
            possible_end+=h1*weight
            if linked:
                linked_universe += weight
            # Audit scalable paid and free matched units together, with unknown provenance at either extreme.
            definitely_gained = kh1>h
            could_have_gained = h1>kh0
            minimum_change = s1+f1-(s+f)-(h-kh0)
            maximum_change = s1+f1+(h1-kh1)-(s+f)
            true_verified = linked and kh0==h and kh1==h1
            if true_verified and definitely_gained:
                observed_gain+=weight
                observed_switch_numerator+=(s1+f1-s-f)*weight
            if linked and definitely_gained:
                optimistic_switch+=minimum_change*weight
                adverse_switch+=maximum_change*weight
            elif could_have_gained:
                optimistic_switch+=min(minimum_change,0)*weight
                adverse_switch+=max(maximum_change,0)*weight
                if not linked:
                    missing_potential+=weight

        for i,(verified,potential,scale) in enumerate(((known_start,possible_start,earlier_s),(known_end,possible_end,later_s))):
            frozen[i][0]+=verified*ref_h*sw
            frozen[i][1]+=(scale+potential-verified)*ref_s*sw
            optimistic[i][0]+=potential*ref_h*sw
            optimistic[i][1]+=scale*ref_s*sw
            verified_only[i][0]+=verified*ref_h*sw
            verified_only[i][1]+=scale*ref_s*sw
            high_nominal=1+plan["higher_human_prices"][slot] if i else 1
            visible[i]+=potential*ref_h*sw*high_nominal
        quantity_low=(known_end-possible_start)/weight_sum
        quantity_high=(possible_end-known_start)/weight_sum
        use="passes" if quantity_low>0 else "below" if quantity_high<=0 else "unresolved"
        switch=("unresolved" if linked_universe<.70*weight_sum or observed_gain==0 else
                "passes" if adverse_switch<0 else "below" if optimistic_switch>=0 else "unresolved")
        both="below" if "below" in (use,switch) else "passes" if use==switch=="passes" else "unresolved"
        market_rows.append({
            "set":market,"initial_paid_human_per_cu":round(earlier_h/weight_sum,7),"final_paid_human_per_cu":round(later_h/weight_sum,7),
            "human_change_lower":round(quantity_low,7),"human_change_upper":round(quantity_high,7),
            "initial_paid_scalable_per_cu":round(earlier_s/weight_sum,7),"final_paid_scalable_per_cu":round(later_s/weight_sum,7),
            "initial_free_scalable_per_cu":round(earlier_f/weight_sum,7),"final_free_scalable_per_cu":round(later_f/weight_sum,7),
            "linked_share":round(linked_universe/weight_sum,7),"unlinked_possible_gainers_share":round(missing_potential/weight_sum,7),
            "linked_verified_gainers_share":round(observed_gain/weight_sum,7),
            "scalable_unit_change_per_verified_gainer":round(observed_switch_numerator/observed_gain,7) if observed_gain else "",
            "panel_lower_signed_unit_total_per_cu":round(optimistic_switch/weight_sum,7),
            "panel_upper_signed_unit_total_per_cu":round(adverse_switch/weight_sum,7),
            "quantity_gate":use,"substitution_gate":switch,"same_set_quantity_and_substitution":both,
        })

    initial_nominal=visible[0]/(visible[0]+optimistic[0][1])
    final_nominal=visible[1]/(visible[1]+optimistic[1][1])
    initial_point=optimistic[0][0]/sum(optimistic[0])
    final_point=optimistic[1][0]/sum(optimistic[1])
    s0_low=frozen[0][0]/sum(frozen[0])
    s1_low=frozen[1][0]/sum(frozen[1])
    lo,hi=s1_low-initial_point,final_point-s0_low
    verified_share_change=verified_only[1][0]/sum(verified_only[1])-verified_only[0][0]/sum(verified_only[0])
    price="passes" if lo>=.05 else "unresolved" if hi>=.05 else "below"
    matches=sum(r["same_set_quantity_and_substitution"]=="passes" for r in market_rows)
    possible=sum(r["same_set_quantity_and_substitution"]!="below" for r in market_rows)
    pair_gate="passes" if matches>=2 else "below" if possible<2 else "unresolved"
    n,effect,status_lo,status_hi,motive=visibility_effect(plan)
    if "below" in (price,pair_gate,motive):
        result="below_strict_gate"
    elif "unresolved" in (price,pair_gate,motive):
        result="unresolved"
    else:
        result="verified_shift"
    if produce_details:
        for _,w,_,bits in sample:
            evidence = [units(initial,draws,plan,j) for j,(initial,draws) in enumerate(bits)]
            participation0+=w*any(b[0][0]>0 for b in bits)
            participation1+=w*any(v[0][0]>0 for v in evidence)
            confirmed_participation0+=w*any(v[1]>0 for v in evidence)
            confirmed_participation1+=w*any(v[2]>0 for v in evidence)
    return {
        "reference_budget_scarce_share_initial":round(initial_point,7),"reference_budget_scarce_share_final":round(final_point,7),
        "reference_share_change_pp":round(100*(final_point-initial_point),6),
        "bounded_share_change_lower_pp":round(100*lo,6),"bounded_share_change_upper_pp":round(100*hi,6),
        "strict_verified_only_share_change_pp":round(100*verified_share_change,6),
        "current_price_share_change_pp":round(100*(final_nominal-initial_nominal),6),
        "initial_weighted_paired_budget_per_cu":round(sum(optimistic[0])/weight_sum,2),
        "final_weighted_paired_budget_per_cu":round(sum(optimistic[1])/weight_sum,2),
        "initial_scarce_paid_participation":round(participation0/weight_sum,7),"final_scarce_paid_participation":round(participation1/weight_sum,7),
        "initial_confirmed_paid_participation_lower":round(confirmed_participation0/weight_sum,7),
        "final_confirmed_paid_participation_lower":round(confirmed_participation1/weight_sum,7),
        "status_experiment_sample_per_arm":n,"choice_effect_pp":round(100*effect,6) if n else "",
        "choice_effect_lower_pp":round(100*status_lo,6) if n else "","choice_effect_upper_pp":round(100*status_hi,6) if n else "",
        "certified_same_sets":matches,"possible_same_sets":possible,"frozen_share_gate":price,"paired_gate":pair_gate,
        "status_gate":motive,"strict_result":result,
    },market_rows


def backsolve(spec, plan, sample):
    lo,hi=0,1000
    while hi-lo>1:
        mid=(lo+hi)//2
        trial={**plan,"locked_switch_factor":mid/1000}
        row,_=calculate(spec,trial,sample,produce_details=False)
        if row["reference_share_change_pp"]>=plan["substitution_target_pp"]:
            hi=mid
        else:
            lo=mid
    return hi/1000
