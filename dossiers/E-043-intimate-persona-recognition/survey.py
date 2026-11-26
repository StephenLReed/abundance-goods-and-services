"""Synthetic independent use and recognition probability frames."""

from collections import defaultdict
from dataclasses import dataclass
from random import Random

WEIGHTS=(.140,.138,.107,.118,.100,.112,.160,.125)
WORLDS={
    "base":(.0042,.17,.019,.008,False),
    "central":(.0152,.244,.021,.011,False),
    "series_high":(.0347,.415,.018,.007,False),
    "recognized_without_sustained_use":(.0048,.44,.012,.009,False),
    "wording_sensitive":(.019,.278,.052,.009,False),
    "near_one_percent":(.011,.31,.015,.014,False),
    "five_percent_variant":(.060,.40,.017,.009,False),
    "consent_to_audit_missing":(.016,.39,.016,.56,False),
    "engagement_counts_overclaim":(.009,.31,.021,.014,True),
}
LABELS=("clearly_recognized","probably_recognized","probably_outside","clearly_outside","unsure_or_prefer_no_response")


@dataclass(frozen=True)
class Adult:
    original: str
    region_group: int
    psu: str
    weight: float
    preliminary: str
    probability_of_independent_audit: float
    audit_assigned: bool
    usable_opt_in_audit: bool
    valid_original_scope: bool
    voluntarily_chosen_identical_persona: bool
    independent_ai_awareness_and_intimacy_attestations: bool
    voluntary_days_each_period: tuple[int,...]

    @property
    def verified(self):
        return (self.valid_original_scope and self.voluntarily_chosen_identical_persona
                and self.independent_ai_awareness_and_intimacy_attestations and min(self.voluntary_days_each_period)>=4)

    def export(self,scenario):
        return {"scenario":scenario,"original":self.original,"region_group":self.region_group,"psu":self.psu,"weight":self.weight,
                "preliminary":self.preliminary,"probability_of_independent_audit":self.probability_of_independent_audit,
                "audit_assigned":self.audit_assigned,"usable_opt_in_audit":self.usable_opt_in_audit,
                "valid_original_scope":self.valid_original_scope if self.usable_opt_in_audit else "",
                "same_persona":self.voluntarily_chosen_identical_persona if self.usable_opt_in_audit else "",
                "awareness_and_self_definition":self.independent_ai_awareness_and_intimacy_attestations if self.usable_opt_in_audit else "",
                "verified_voluntary_days":"|".join(map(str,self.voluntary_days_each_period)) if self.usable_opt_in_audit else "",
                "verified_sustained_use":self.verified if self.usable_opt_in_audit else ""}


def originals(world):
    frequency,_,_,gap,overclaim=WORLDS[world]
    rng=Random(35119)
    for s,w in enumerate(WEIGHTS):
        for p in range(10):
            shift=rng.uniform(-.22,.22)+(.05 if s%2 else -.06)
            for i in range(230):
                success=rng.random()<frequency*(1+shift)
                awareness=success or rng.random()<.73
                same=success or rng.random()<.45
                evidence=success or rng.random()<.40
                days=(5,4,6) if success else rng.choice(((0,0,0),(1,3,7),(5,4,5),(4,3,4)))
                if not success and awareness and same and evidence and min(days)>=4:
                    days=(days[0],0,days[2])
                reached=rng.random()<.96-.014*(s%2)
                pre=rng.random()<(.94 if success else .245 if overclaim else .008)
                result=("claimed" if pre else "no") if reached else "unreached"
                chance={"claimed":.88,"no":.67,"unreached":.78}[result]
                selected=rng.random()<chance
                usable=selected and rng.random()>=gap+(.095 if not reached else 0)
                yield Adult(f"{s}-{p}-{i}",s,f"{s}-{p}",w/2300,result,chance,selected,usable,evidence,same,awareness,days)


def collapse(rows):
    groups=defaultdict(lambda:defaultdict(float))
    for r in rows:
        s=groups[r.region_group,r.psu]
        k=r.preliminary
        s[k,"scope"]+=r.weight
        if r.audit_assigned:
            weighted=r.weight/r.probability_of_independent_audit
            s[k,"audit"]+=weighted
            s[k,"unknown"]+=weighted*(not r.usable_opt_in_audit)
            s[k,"proven"]+=weighted*(r.usable_opt_in_audit and r.verified)
    strata=defaultdict(list)
    for (s,_),value in groups.items():
        strata[s].append(value)
    return list(strata.values())


def use_estimate(groups):
    proven=unknown=original=claimed=responses=0.
    for group in groups:
        local=defaultdict(float)
        for psu in group:
            for k,v in psu.items():
                local[k]+=v
        for result in ("claimed","no","unreached"):
            n=local[result,"scope"]
            original+=n
            claimed+=n*(result=="claimed")
            responses+=n*(result!="unreached")
            if not local[result,"audit"]:
                unknown+=n
                continue
            calibration=n/local[result,"audit"]
            proven+=calibration*local[result,"proven"]
            unknown+=calibration*local[result,"unknown"]
    return proven/original,unknown/original,claimed/responses


def recognition_originals(world):
    _,recognition,sensitivity,_,_=WORLDS[world]
    rng=Random(96951)
    secondary=Random(47910)
    for s,w in enumerate(WEIGHTS):
        for p in range(10):
            cluster_effect=rng.uniform(-.035,.035)
            arms=[(version,order) for version in ("A","B") for order in ("positive_first","negative_first")]*30
            rng.shuffle(arms)
            for i,(version,order) in enumerate(arms):
                unresolved=rng.random()<.018+.012*(s%2)
                positive=rng.random()<recognition+cluster_effect+(-sensitivity if version=="A" else sensitivity)+(.009 if order=="positive_first" else -.009)
                if unresolved:
                    answer="unreached"
                elif positive:
                    answer=LABELS[int(rng.random()<.60)]
                else:
                    answer=rng.choices(LABELS[2:],weights=(.37,.39,.24),k=1)[0]
                approval=positive and rng.random()<.58 or rng.random()<.03
                equality=positive and rng.random()<.12 or rng.random()<.011
                conscious=positive and rng.random()<.08 or rng.random()<.012
                previous=rng.random()<(.058+.016*s)
                infidelity=secondary.random()<(.29 if positive else .19)
                yield {"scenario":world,"original":f"recognition-{s}-{p}-{i}","stratum":s,"psu":f"{s}-{p}","weight":w/1200,
                       "wording":version,"direction":order,"response":answer,"ever_adult_companionship_reported":previous,
                       "approval":approval if not unresolved else "","marriage_equivalence":equality if not unresolved else "",
                       "belief_in_consciousness":conscious if not unresolved else "",
                       "calls_it_infidelity_in_separate_agreement_vignette":infidelity if not unresolved else ""}


def recognition_groups(records):
    groups=defaultdict(lambda:[0.,0.,0.])
    for r in records:
        value=groups[r["stratum"],r["psu"]]
        value[0]+=r["weight"]
        value[1]+=r["weight"]*(r["response"] in LABELS[:2])
        # Explicit unsure or prefer not to answer remains nonpositive.
        value[2]+=r["weight"]*(r["response"]=="unreached")
    by_stratum=defaultdict(list)
    for (s,_),groups in groups.items():
        by_stratum[s].append(groups)
    return list(by_stratum.values())


def recognition_estimate(groups):
    n,y,missing=[sum(cell[i] for group in groups for cell in group) for i in range(3)]
    return y/n,missing/n


def confidence(groups,estimator):
    rng=Random(992453)
    n=399
    sample=[estimator([rng.choices(group,k=len(group)) for group in groups]) for _ in range(n)]
    lower=sorted(r[0] for r in sample)[int(n*.05)]
    upper=min(1,sorted(r[0]+r[1] for r in sample)[n-1-int(n*.05)])
    return lower,upper


def category(lower,upper,threshold):
    return "passed" if lower>=threshold else "below" if upper<threshold else "unresolved"


def surveys():
    usage,recognition,joint,use_raw,soc_raw,methods=[],[],[],[],[],[]
    for world in WORLDS:
        use=list(originals(world))
        groups=collapse(use)
        point,gap,claim=use_estimate(groups)
        low_use,high_use=confidence(groups,use_estimate)
        for floor in (.01,.05):
            usage.append({"world":world,"original_use_adults":len(use),"verified_audit_participants":sum(v.usable_opt_in_audit for v in use),
                          "fixed_use_floor":floor,"raw_claims_among_reached":round(claim,8),"verified_point":round(point,8),
                          "unresolved_share":round(gap,8),"lower_95_one_sided":round(low_use,8),"upper_95_one_sided":round(high_use,8),
                          "assessment":category(low_use,high_use,floor)})
        soc=list(recognition_originals(world))
        if world in {"central","series_high","consent_to_audit_missing"}:
            use_raw.extend(r.export(world) for r in use if r.psu.endswith("-0"))
        if world in {"central","series_high","wording_sensitive"}:
            soc_raw.extend(r for r in soc if r["psu"].endswith("-0"))
        variants={"all":soc}
        for version in ("A","B"):
            variants[version]=[r for r in soc if r["wording"]==version]
            for direction in ("positive_first","negative_first"):
                variants[f"{version}_{direction}"]=[r for r in variants[version] if r["direction"]==direction]
        for interest in (True,False):
            variants[f"prior_broad_use={interest}"]=[r for r in soc if r["ever_adult_companionship_reported"]==interest]
        result={}
        for label,records in variants.items():
            groups=recognition_groups(records)
            point,gap=recognition_estimate(groups)
            lo,hi=confidence(groups,recognition_estimate)
            result[label]=(lo,hi)
            recognition.append({"world":world,"assigned_vignette_group":label,"original_independent_adults":len(records),
                                "weighted_positive_point":round(point,8),"unreachable_unresolved":round(gap,8),
                                "lower_95":round(lo,8),"upper_95":round(hi,8),"recognition_25_percent":category(lo,hi,.25),
                                "recognition_50_percent":category(lo,hi,.50)})
        know=sum(r["weight"] for r in soc)
        methods.append({"world":world,"frame_before_response":len(soc),
                        "weighted_approval":round(sum(r["weight"] for r in soc if r["approval"] is True)/know,8),
                        "weighted_marriage_equivalence":round(sum(r["weight"] for r in soc if r["marriage_equivalence"] is True)/know,8),
                        "weighted_belief_conscious":round(sum(r["weight"] for r in soc if r["belief_in_consciousness"] is True)/know,8),
                        "weighted_infidelity_in_separate_agreement_vignette":round(sum(r["weight"] for r in soc if r["calls_it_infidelity_in_separate_agreement_vignette"] is True)/know,8)})
        for u in (.01,.05):
            for r in (.25,.50):
                use_ver=category(low_use,high_use,u)
                soc_ver=category(*result["all"],r)
                joint_pass=use_ver=="passed" and soc_ver=="passed"
                joint.append({"world":world,"same_adults_required_for_both_national_outcomes":False,"usage_threshold":u,
                              "recognition_threshold":r,"verified_use":use_ver,"verified_recognition":soc_ver,
                              "joint_event": "passed" if joint_pass else "below" if "below" in {use_ver,soc_ver} else "unresolved",
                              "wording_robust_both_prespecified_versions":all(category(*result[x],r)=="passed" for x in ("A","B"))})
    return {"survey_use":usage,"survey_recognition":recognition,"paired_national_thresholds":joint,
            "use_example_originals":use_raw,"recognition_example_originals":soc_raw,"separate_social_constructs":methods}
