"""Synthetic occupied-household reach with probability verification and unresolved bounds."""

from collections import defaultdict
from dataclasses import dataclass
from random import Random

# Synthetic design weights for geography and tenure, not a population microdata estimate.
STRATA=((.156,.056),(.187,.070),(.217,.110),(.133,.071))
MIX={
    "base":(.025,.91,.01,False),
    "central":(.085,.91,.01,False),
    "series_high":(.803,.94,.01,False),
    "near_threshold":(.106,.91,.02,False),
    "inspections_missing":(.145,.93,.48,False),
    "separate_room_claims":(.059,.91,.013,True),
}


@dataclass(frozen=True)
class Home:
    scenario: str
    original: str
    stratum: str
    psu: str
    tenure: str
    base_weight: float
    preliminary: str
    audit_probability: float
    assigned_audit: bool
    usable_independent_audit: bool
    actual_bedroom: bool
    actual_bathroom: bool
    same_scoped_contract: bool
    verified_no_capture: bool

    @property
    def joint_original_passes(self):
        return self.actual_bedroom and self.actual_bathroom and self.same_scoped_contract and self.verified_no_capture

    def published(self):
        result=vars(self).copy()
        for key in ("actual_bedroom","actual_bathroom","same_scoped_contract","verified_no_capture"):
            result[key]=result[key] if self.usable_independent_audit else ""
        result["linked_household_pass"]=self.joint_original_passes if self.usable_independent_audit else ""
        return result


def sample(label):
    anchor,response,missing,overclaim=MIX[label]
    rng=Random(47311)
    for i,regions in enumerate(STRATA):
        for j,weight in enumerate(regions):
            tenure=("owner","renter")[j]
            stratum=f"{i}/{tenure}"
            for psu in range(10):
                shared=rng.uniform(-.016,.016)-.016*j+.003*i
                for k in range(56):
                    linked=rng.random()<anchor+shared
                    bed=linked or rng.random()<.32
                    bath=linked or rng.random()<.26
                    contract=linked
                    scope=linked or rng.random()<.84
                    contact=rng.random()<response-.07*j
                    yes=rng.random()<(.95 if linked else .80 if overclaim and (bed or bath) else .045)
                    preliminary=("yes" if yes else "no") if contact else "unanswered"
                    rate={"yes":.79,"no":.60,"unanswered":.77}[preliminary]
                    selected=rng.random()<rate
                    usable=selected and rng.random()>=missing+(0.11 if not contact else 0)
                    yield Home(label,f"{i}-{j}-{psu}-{k}",stratum,f"{i}-{j}-{psu}",tenure,weight/560,
                               preliminary,rate,selected,usable,bed,bath,contract,scope)


def by_cluster(rows):
    cells=defaultdict(lambda:defaultdict(float))
    for h in rows:
        g=cells[h.stratum,h.psu]
        k=h.preliminary
        g[k,"total"]+=h.base_weight
        if h.assigned_audit:
            w=h.base_weight/h.audit_probability
            g[k,"audited"]+=w
            g[k,"unknown"]+=w*(not h.usable_independent_audit)
            g[k,"matched"]+=w*(h.usable_independent_audit and h.joint_original_passes)
    groups=defaultdict(list)
    for (s,_),cell in cells.items():
        groups[s].append(cell)
    return list(groups.values())


def estimate(strata):
    original=verified=unknown=naive_yes=answered=0.
    for stratum in strata:
        totals=defaultdict(float)
        for cluster in stratum:
            for key,value in cluster.items():
                totals[key]+=value
        for key in ("yes","no","unanswered"):
            mass=totals[key,"total"]
            original+=mass
            naive_yes+=mass*(key=="yes")
            answered+=mass*(key!="unanswered")
            denom=totals[key,"audited"]
            if not denom:
                unknown+=mass
                continue
            factor=mass/denom
            unknown+=factor*totals[key,"unknown"]
            verified+=factor*totals[key,"matched"]
    return verified/original,unknown/original,naive_yes/answered


def summarize(label,rows,group="all"):
    groups=by_cluster(rows)
    point,unknown,self_report=estimate(groups)
    rng=Random(52927)
    size=399 if group=="all" else 199
    reps=[estimate([rng.choices(g,k=len(g)) for g in groups]) for _ in range(size)]
    lower=sorted(r[0] for r in reps)[int(size*.05)]
    upper=min(1.,sorted(r[0]+r[1] for r in reps)[size-1-int(size*.05)])
    status="passed" if lower>=.10 else "below" if upper<.10 else "unresolved"
    return {"scenario":label,"group":group,"original_occupied_sampled":len(rows),
            "independent_audits":sum(r.usable_independent_audit for r in rows),
            "self_reported_among_respondents":round(self_report,7),
            "verified_weighted_share":round(point,7),"unresolved_weighted_may_qualify":round(unknown,7),
            "one_sided_lower_95":round(lower,7),"one_sided_upper_95":round(upper,7),"ten_percent_gate":status}


def replay():
    original,results,tenure=[],[],[]
    for label in MIX:
        homes=list(sample(label))
        results.append(summarize(label,homes))
        if label in {"central","series_high","inspections_missing","separate_room_claims"}:
            original.extend(h.published() for h in homes)
        if label in {"central","series_high","inspections_missing"}:
            for group in ("owner","renter"):
                tenure.append(summarize(label,[h for h in homes if h.tenure==group],group))
    return {"national_originals":original,"national_verification":results,"national_tenure_screen":tenure}
