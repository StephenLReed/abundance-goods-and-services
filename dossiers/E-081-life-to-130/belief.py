"""Independent stratified belief polls with item bounds and comparable wording."""

from math import sqrt, floor
from random import Random
from statistics import NormalDist

Z90 = NormalDist().inv_cdf(.95)


def inherit(cases):
    results = {}
    for name, plan in cases.items():
        results[name] = {**results.get(plan.get("inherit"), {}), **plan}
    return results


def population_frame(config, which):
    rng=Random(config["frames"][which]["seed"])
    design=config["frames"][which]
    age_composition=list(zip(config["weights_age"].items(),design["age_composition"],strict=True))
    scale=sum(frac*effect for (_,frac),effect in age_composition)
    allocated=0
    for i,((ages,age_weight),oversample) in enumerate(age_composition):
        for j,(region,region_weight) in enumerate(config["weights_region"].items()):
            expected=design["n"]*age_weight*region_weight*oversample/scale
            size=design["n"]-allocated if (i,j)==(3,3) else round(expected)
            allocated+=size
            gen=[]
            for _ in range(size):
                gen.append((rng.randint(*config["age_ranges"][ages]), tuple(rng.random() for _ in range(5)),rng.gauss(0,10.0)))
            yield ages,region,age_weight*region_weight,gen


def answer(plan, sample, multiplier):
    age,draws,ordinary=sample
    branch,refusal,variant,tier,feel=draws
    if refusal < plan["unknown"]:
        if variant<.22:
            return "age_inconsistent",age-1
        if variant<.52:
            return "ambiguous",None
        return ("refused" if variant<.67 else "unsure"),None
    probability=((1-plan["salient_exposure"])*plan["background_130"]+
                 plan["salient_exposure"]*plan["exposed_130"])*multiplier
    if branch<probability:
        reported=140+13*feel if tier<plan["p140_if130"] else 130+9*feel
    elif tier<plan["p120_if_below130"]:
        reported=120+9*feel
    else:
        reported=max(age, min(119,plan["age_center"]+ordinary))
    value=floor(reported)
    return ("numeric_valid",value) if value>=age else ("age_inconsistent",value)


def score_frame(config, plan, frame, named):
    rows=[]
    region_effect={"Northeast":.97,"Midwest":.95,"South":1.01,"West":1.04}
    observed_ages={}
    for ages,region,w,sample in frame:
        multiplier=config["age_effect"][ages]*region_effect[region]*plan.get(f"{named.lower()}_effect",1.0)
        responses=[answer(plan,item,multiplier) for item in sample]
        vals=[v for flag,v in responses if flag=="numeric_valid"]
        missing=len(sample)-len(vals)
        for value in vals:
            observed_ages[value]=observed_ages.get(value,0)+w/len(sample)
        for cutoff in (120,130,140):
            qualified=sum(v>=cutoff for v in vals)
            lower=qualified/len(sample)
            upper=(qualified+missing)/len(sample)
            deff=config["frames"][named]["design_effect"]
            rows.append({"survey":named,"age_group":ages,"region":region,"national_weight":round(w,8),
                         "respondents":len(sample),"unresolved_items":missing,
                         "unsure":sum(flag=="unsure" for flag,_ in responses),"refused":sum(flag=="refused" for flag,_ in responses),
                         "age_inconsistent":sum(flag=="age_inconsistent" for flag,_ in responses),
                         "ambiguous":sum(flag=="ambiguous" for flag,_ in responses),
                         "cutoff":cutoff,"at_least_cutoff":qualified,"known_share":lower,"possible_share":upper,
                         "var_lower":deff*w*w*lower*(1-lower)/(len(sample)-1),
                         "var_upper":deff*w*w*upper*(1-upper)/(len(sample)-1)})
    half=sum(observed_ages.values())/2
    median=None
    mass=0
    for age,share in sorted(observed_ages.items()):
        mass+=share
        if mass>=half:
            median=age
            break
    return rows,median


def score_pairs(points, plan):
    a,b=points
    lower=(a["lower"]+b["lower"])/2
    upper=(a["upper"]+b["upper"])/2
    l90=max(0,lower-Z90*sqrt(a["var_lower"]+b["var_lower"])/2)
    u90=min(1,upper+Z90*sqrt(a["var_upper"]+b["var_upper"])/2)
    conflict=max(
        a["lower"]-b["upper"]-Z90*sqrt(a["var_lower"]+b["var_upper"]),
        b["lower"]-a["upper"]-Z90*sqrt(b["var_lower"]+a["var_upper"]),
    )>0
    eligible = plan.get("common_instrument",True) and plan.get("independent",True) and not conflict
    if not eligible:
        gate="unresolved"
    elif min(a["lower"],b["lower"],l90)>=.50:
        gate="passes"
    elif max(a["upper"],b["upper"],u90)<.50:
        gate="below"
    else:
        gate="unresolved"
    return {
        "pooled_known_share":round(lower,8),"pooled_possible_share":round(upper,8),
        "combined_lower_design_90":round(l90,8),"combined_upper_design_90":round(u90,8),
        "material_between_survey_conflict":conflict,
        "comparable_independent_instruments":eligible,"score":gate
    }


def score_case(config, plan, frames):
    strata,centers=[],{}
    for label,base in frames.items():
        rows,centers[label]=score_frame(config,plan,base,label)
        strata.extend(rows)
    individual=[]
    combined=[]
    for cutoff in (120,130,140):
        stats=[]
        for key in frames:
            subset=[r for r in strata if r["survey"]==key and r["cutoff"]==cutoff]
            lower=sum(r["known_share"]*r["national_weight"] for r in subset)
            upper=sum(r["possible_share"]*r["national_weight"] for r in subset)
            point={"lower":lower,"upper":upper,**{bound:sum(r[bound] for r in subset) for bound in ("var_lower","var_upper")}}
            stats.append(point)
            individual.append({"survey":key,"cutoff":cutoff,
                               "median_valid_numeric_answer":centers[key],"known_lower":round(lower,8),
                               "possible_upper":round(upper,8),"original_n":sum(r["respondents"] for r in subset),
                               "nonresponses":sum(r["unresolved_items"] for r in subset)})
        combined.append({"cutoff":cutoff,**score_pairs(stats,plan)})
    return combined,individual,strata


def target_visibility(config, plan, frames):
    low,high=0,1000
    while high-low>1:
        mid=(low+high)//2
        replay,_,_=score_case(config,{**plan,"salient_exposure":mid/1000},frames)
        if replay[1]["combined_lower_design_90"]>=plan["high_lower_target"]:
            high=mid
        else:
            low=mid
    return high/1000
