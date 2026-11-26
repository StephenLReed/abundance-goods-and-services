"""Synthetic weighted probability venue study with two-phase verification."""

from collections import defaultdict
from random import Random

FIELDS=("broad_qualified_projection","literal_aerial_chip")
N_PER_CLUSTER=150
CLUSTERS_IN_STRATUM=12
STRATA_REGIONS=2


def simulate_rooms(plan, shares, case, gap=.022, misleading_listing=False):
    rng=Random(43828)
    for i,(category,w) in enumerate(shares.items()):
        broad,literal=plan[category]
        for region in range(STRATA_REGIONS):
            s=i*STRATA_REGIONS+region
            for p in range(CLUSTERS_IN_STRATUM):
                shift=rng.uniform(-.03,.03)
                for j in range(N_PER_CLUSTER):
                    u=rng.random()
                    actual_broad=u<broad+shift
                    actual_literal = actual_broad and rng.random() < literal/max(broad,1e-6)
                    contact=rng.random()<(.94 if region==0 else .90)
                    claimed=rng.random()<(.93 if actual_literal else .44 if misleading_listing else .053)
                    claimed_broad=rng.random()<(.93 if actual_broad else .49 if misleading_listing else .049) or claimed
                    preliminary=("literal" if claimed else "alternative" if claimed_broad else "no") if contact else "unreachable"
                    p_audit={"literal":.93,"alternative":.88,"no":.67,"unreachable":.82}[preliminary]
                    sampled=rng.random()<p_audit
                    proof=sampled and rng.random()>gap+(.09 if not contact else 0)
                    yield {"case":case,"original":f"r-{i}-{region}-{p}-{j}","venue_stratum":category,"region_group":region,
                           "weight":w/(STRATA_REGIONS*CLUSTERS_IN_STRATUM*N_PER_CLUSTER),"stratum":s,"cluster":p,
                           "preliminary_claim":preliminary,"audit_selection_probability":p_audit,"randomly_selected":sampled,
                           "opted_in_audit_evidence_available":proof,
                           **dict(zip(FIELDS,(actual_broad,actual_literal) if proof else ("","")))}


def groups(records):
    b=defaultdict(lambda:defaultdict(float))
    for r in records:
        c=b[r["stratum"],r["cluster"]]
        kind=r["preliminary_claim"]
        weight=r["weight"]
        c[kind,"original"]+=weight
        if r["randomly_selected"]:
            audited=weight/r["audit_selection_probability"]
            c[kind,"audited"]+=audited
            c[kind,"unresolved"]+=audited*(not r["opted_in_audit_evidence_available"])
            for k in FIELDS:
                c[kind,k]+=audited*(r[k] is True)
    return [[b[s,p] for p in range(CLUSTERS_IN_STRATUM)] for s in sorted({s for s,_ in b})]


def point(strata):
    count=unknown=claimed=0.
    rates=defaultdict(float)
    for group in strata:
        acc=defaultdict(float)
        for cluster in group:
            for k,v in cluster.items():
                acc[k]+=v
        for x in ("literal","alternative","no","unreachable"):
            original=acc[x,"original"]
            count+=original
            claimed+=original*(x=="literal")
            if not acc[x,"audited"]:
                unknown+=original
                continue
            correction=original/acc[x,"audited"]
            unknown+=correction*acc[x,"unresolved"]
            for k in FIELDS:
                rates[k]+=correction*acc[x,k]
    return ({k:rates[k]/count for k in FIELDS},unknown/count,claimed/count)


def survey(worlds,shares):
    plan={x:{r["venue_type"]:(r["broad_use_rate"],r["literal_use_rate"]) for r in worlds if r["case"]==x}
          for x in ("base","central","high")}
    plan.update({
        "close_to_ten_percent":{k:(.34,.104) for k in shares},
        "missing_permission_for_audit":{k:(.49,.147) for k in shares},
        "venue_listing_overclaims":{k:(.24,.045) for k in shares},
    })
    outcomes,raw=[],[]
    for name,values in plan.items():
        rows=list(simulate_rooms(values,shares,name,.42 if name=="missing_permission_for_audit" else .021,name=="venue_listing_overclaims"))
        matched=groups(rows)
        est,gap,claims=point(matched)
        rng=Random(64228)
        sims=[point([rng.choices(g,k=len(g)) for g in matched]) for _ in range(399)]
        for k in FIELDS:
            lo=sorted(s[0][k] for s in sims)[19]
            hi=min(1.,sorted(s[0][k]+s[1] for s in sims)[379])
            outcomes.append({"case":name,"scope":k,"original_bookable_rooms":len(rows),"initial_literal_claim_share":round(claims,8),
                             "verified_original_point":round(est[k],8),"unresolved_share":round(gap,8),
                             "one_sided_95_lower":round(lo,8),"one_sided_95_upper":round(hi,8),
                             "ten_percent_prevalence":"passes" if lo>=.1 else "below" if hi<.1 else "unresolved"})
        if name in {"central","high","venue_listing_overclaims"}:
            raw.extend(r for r in rows if r["cluster"]==0 and int(r["original"].split("-")[-1])<60)
    return {"survey_thresholds":outcomes,"survey_original_sample_examples":raw}
