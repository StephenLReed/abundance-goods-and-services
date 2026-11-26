"""Probability-frame fixtures on distinct original eligible households with audit nonresponse."""

from collections import defaultdict
from random import Random

STRATA = (.077,.093,.083,.092,.107,.068,.098,.064,.093,.058,.102,.065)
# Numeric inputs are planning fixtures, after matching eligibility and chronology as in operation.py.
FAULTS = {
    "near_quarter": (.480,.250,.176,.015,False),
    "near_majority": (.68,.507,.39,.021,False),
    "missing_consent_to_audit": (.51,.306,.231,.46,False),
    "installed_apps_misclassified": (.44,.101,.063,.019,True),
    "reported_but_scope_revoked": (.33,.15,.11,.025,True),
}
FIELDS = ("verified_any","verified_fleet","verified_fleet_dual_context")


def synthesize(name, probabilities, gap, overclaim):
    any_rate, fleet_rate, dual_rate = probabilities
    rng = Random(69121)
    for s,weight in enumerate(STRATA):
        for p in range(10):
            shift=rng.uniform(-.038,.038)+(.013 if s%2==0 else -.017)
            for i in range(160):
                w=weight/1600
                experience=rng.random()
                planned_fleet=experience<fleet_rate+shift
                planned_any=experience<any_rate+shift
                dual=experience<dual_rate+shift
                preliminary_fleet=rng.random()<(.94 if planned_fleet else .43 if overclaim else .043)
                preliminary_any=rng.random()<(.94 if planned_any else .43 if overclaim else .045) or preliminary_fleet
                reached=rng.random()<( .96 if s%2==0 else .93)
                group="fleet" if preliminary_fleet else "other" if preliminary_any else "no"
                if not reached:
                    group="unreached"
                p_audit={"fleet":.92,"other":.88,"no":.64,"unreached":.79}[group]
                selected=rng.random()<p_audit
                known=selected and rng.random()>gap+(.08 if not reached else 0)
                verified=[planned_any,planned_fleet,dual]
                yield {"case":name,"original":f"h-{s}-{p}-{i}","stratum":s,"cluster":p,
                       "guardian_child_index_age":"5–12" if s%2==0 else "13–17",
                       "original_weight":w,"preliminary":group,"random_audit_probability":p_audit,
                       "selected_for_audit":selected,"independent_verification_available":known,
                       **{field:(v if known else "") for field,v in zip(FIELDS,verified)}}


def clusters(original):
    raw=defaultdict(lambda:defaultdict(float))
    for r in original:
        group=raw[r["stratum"],r["cluster"]]
        preliminary=r["preliminary"]
        w=r["original_weight"]
        group[preliminary,"original"]+=w
        if r["selected_for_audit"]:
            a=w/r["random_audit_probability"]
            group[preliminary,"audit"]+=a
            group[preliminary,"uncertain"]+=a*(not r["independent_verification_available"])
            for field in FIELDS:
                group[preliminary,field]+=a*(r[field] is True)
    return [tuple(raw[s,p] for p in range(10)) for s in range(len(STRATA))]


def estimate(groups):
    original=uncertain=stated_fleet=0.
    valid=[0.]*3
    for group in groups:
        agg=defaultdict(float)
        for cluster in group:
            for k,v in cluster.items():
                agg[k]+=v
        for preliminary in ("fleet","other","no","unreached"):
            n=agg[preliminary,"original"]
            original+=n
            stated_fleet+=n*(preliminary=="fleet")
            if not agg[preliminary,"audit"]:
                uncertain+=n
                continue
            adjustment=n/agg[preliminary,"audit"]
            uncertain+=adjustment*agg[preliminary,"uncertain"]
            for i,field in enumerate(FIELDS):
                valid[i]+=adjustment*agg[preliminary,field]
    return [x/original for x in valid],uncertain/original,stated_fleet/original


def ascertained(group_set, label, name, n):
    point,gap,claimed=estimate(group_set)
    rng=Random(914104)
    simulations=[estimate([rng.choices(g,k=len(g)) for g in group_set]) for _ in range(399)]
    rows=[]
    for i,field in enumerate(FIELDS):
        low=sorted(r[0][i] for r in simulations)[19]
        high=min(1.,sorted(r[0][i]+r[1] for r in simulations)[379])
        for floor in (.25,.50):
            complete = low >= floor if floor == .25 else low > floor
            ruled_out = high < floor if floor == .25 else high <= floor
            rows.append({"world":name,"sample_stratum":label,"original_households":n,"claim_fleet_before_audit":round(claimed,8),
                         "alternative":field,"threshold":floor,"verified_point":round(point[i],8),"unresolved_share":round(gap,8),
                         "lower_one_sided_95":round(low,8),"upper_one_sided_95":round(high,8),
                         "assessment":"passes" if complete else "below" if ruled_out else "unresolved"})
    return rows


def survey(planning):
    scenarios={r["scenario"]:(r["any_exact_rate"],r["strict_fleet_rate"],r["strict_dual_context_rate"],.018,False) for r in planning}
    scenarios.update(FAULTS)
    summary, examples=[],[]
    for name,(a,b,c,gap,overclaim) in scenarios.items():
        frame=list(synthesize(name,(a,b,c),gap,overclaim))
        grouped=clusters(frame)
        summary.extend(ascertained(grouped,"all",name,len(frame)))
        for age,start in (("5–12",0),("13–17",1)):
            summary.extend(ascertained(grouped[start::2],age,name,len(frame)//2))
        if name in {"central","high","missing_consent_to_audit"}:
            examples.extend(r for r in frame if r["cluster"]==0 and int(r["original"].split("-")[-1])<70)
    return {"weighted_reach":summary,"household_survey_example":examples}
