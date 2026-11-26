"""Synthetic national original-adult survey with rare-path and upper-bound checks."""

from collections import defaultdict
from random import Random

FIELDS=("lens","surface","glasses")
INTERSECTIONS=(("lens","surface"),("lens","glasses"),("surface","glasses"),FIELDS)
OUTCOMES=FIELDS+tuple("+".join(paths) for paths in INTERSECTIONS)
GEO_WEIGHTS=(.087,.091,.076,.087,.106,.068,.084,.073,.089,.059,.105,.075)
STRATUM_SIZE=3500
CLUSTER_SIZE=350


def records(name,shares,uncertainty,listing=False):
    rng=Random(9351)
    for s,w in enumerate(GEO_WEIGHTS):
        for cluster in range(10):
            contrast=rng.uniform(-.30,.30)
            for i in range(CLUSTER_SIZE):
                a,b,c=shares
                lens=rng.random()<a*(1+contrast)
                surface=rng.random()<b*(1+contrast*.45)
                glasses=rng.random()<c*(1+contrast*.65)
                claims=[]
                for actual in (lens,surface,glasses):
                    claims.append(rng.random()<(.96 if actual else .19 if listing else .014))
                reached=rng.random()<.97
                label="lens_claim" if claims[0] else "glasses_claim" if claims[2] else "surface_claim" if claims[1] else "no_claims"
                if not reached:
                    label="unreached"
                p_audit={"lens_claim":.96,"glasses_claim":.87,"surface_claim":.81,"no_claims":.62,"unreached":.82}[label]
                sampled=rng.random()<p_audit
                usable=sampled and rng.random()>uncertainty+(.07 if not reached else 0)
                yield {"scenario":name,"original_adult":f"a-{s}-{cluster}-{i}","design_stratum":s,"sample_cluster":cluster,
                       "original_weight":w/STRATUM_SIZE,"preliminary_claim":label,"random_audit_probability":p_audit,
                       "selected_for_audit":sampled,"usable_privacy_safe_outcome_evidence":usable,
                       **dict(zip(FIELDS,(lens,surface,glasses) if usable else ("","","")))}


def collapse(rows):
    primary=defaultdict(lambda:defaultdict(float))
    for r in rows:
        x=primary[r["design_stratum"],r["sample_cluster"]]
        k=r["preliminary_claim"]
        w=r["original_weight"]
        x[k,"original"]+=w
        if r["selected_for_audit"]:
            a=w/r["random_audit_probability"]
            x[k,"audited"]+=a
            x[k,"unknown"]+=a*(not r["usable_privacy_safe_outcome_evidence"])
            for path in FIELDS:
                x[k,path]+=a*(r[path] is True)
            for paths in INTERSECTIONS:
                x[k,"+".join(paths)]+=a*all(r[path] is True for path in paths)
    return [[primary[s,p] for p in range(10)] for s in range(len(GEO_WEIGHTS))]


def adjusted(scope):
    denom=unknown=0.
    totals=defaultdict(float)
    for stratum in scope:
        s=defaultdict(float)
        for p in stratum:
            for k,v in p.items():
                s[k]+=v
        for label in ("lens_claim","glasses_claim","surface_claim","no_claims","unreached"):
            n=s[label,"original"]
            denom+=n
            if not s[label,"audited"]:
                unknown+=n
                continue
            ratio=n/s[label,"audited"]
            unknown+=ratio*s[label,"unknown"]
            for f in OUTCOMES:
                totals[f]+=ratio*s[label,f]
    return tuple(totals[f]/denom for f in OUTCOMES),unknown/denom


def adjudicate(plans):
    cases={a["case"]:((a["lens_reach"],a["surface_reach"],a["glasses_reach"]),.006,False) for a in plans}
    cases.update({
        "glasses_close_to_five_percent":((.0039,.24,.048),.011,False),
        "missing_audit_consent":((.0031,.46,.029),.20,False),
        "glasses_forward_alternative":((.0007,.25,.12),.006,False),
        "sensor_or_ownership_claim_overstates_use":((.00016,.091,.031),.011,True),
    })
    outcomes,examples,joint_cases,overlap=[],[],[],[]
    for case,(proportions,unknown,listing) in cases.items():
        raw=list(records(case,proportions,unknown,listing))
        groups=collapse(raw)
        center,gap=adjusted(groups)
        rng=Random(34028)
        sample=[adjusted([rng.choices(s,k=len(s)) for s in groups]) for _ in range(399)]
        margins={}
        for i,f in enumerate(OUTCOMES):
            lo=sorted(s[0][i] for s in sample)[19]
            hi=min(1,sorted(s[0][i]+s[1] for s in sample)[379])
            if i>=len(FIELDS):
                overlap.append({"case":case,"overlap_paths":f,"count_original_adults":len(raw),
                                "verified_point":round(center[i],9),"unresolved_share":round(gap,9),
                                "one_sided_95_proven_lower":round(lo,9),"one_sided_95_possible_upper":round(hi,9)})
                continue
            threshold={"lens":.001,"surface":.10,"glasses":.05}[f]
            reaches="passes" if lo>=threshold else "below" if hi<threshold else "unresolved"
            scarcity="passes" if hi<threshold else "above" if lo>=threshold else "unresolved"
            margins[f]=scarcity if f=="glasses" else reaches
            outcomes.append({"case":case,"actual_path":f,"count_original_adults":len(raw),
                             "single_use_denominator":True,"verified_point":round(center[i],9),"unresolved_share":round(gap,9),
                             "one_sided_95_proven_lower":round(lo,9),"one_sided_95_possible_upper":round(hi,9),"path_cutoff":threshold,
                             "at_least_cutoff":reaches,"strictly_below_five_percent_only_for_glasses":scarcity if f=="glasses" else ""})
        gates=set(margins.values())
        joint="passes" if gates=={"passes"} else "below" if "below" in gates or "above" in gates else "unresolved"
        joint_cases.append({"case":case,"attains_at_least_0_1_percent_lens":margins["lens"],
                      "attains_at_least_10_percent_surface":margins["surface"],"glasses_below_five_percent":margins["glasses"],
                      "three_path_canon_event":joint})
        if case in {"central","high","missing_audit_consent"}:
            examples.extend(a for a in raw if a["sample_cluster"]==0 and int(a["original_adult"].split("-")[-1])<80)
    return {"observed_population_bounds":outcomes,"joint_population_gate":joint_cases,"audited_population_overlap":overlap,
            "survey_original_examples":examples}
