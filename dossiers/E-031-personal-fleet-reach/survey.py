"""Synthetic probability-frame survey with random verification and weighted uncertainty."""

from collections import defaultdict
from dataclasses import dataclass
from random import Random

AGES = ("18-34", "35-49", "50-64", "65+")
FRAME = ("metro_address", "nonmetro_address", "group_quarters")
AGE_POP = (76047820,70908953,60380892,66882573)
FRAME_SHARE = ((.817,.160,.023),(.831,.154,.015),(.801,.181,.018),(.785,.189,.026))
METRICS = ("fleet","own_mobile","single","apps","any_matched")
SCENARIOS = {
    "base":(.18,.34,.26,.18,.008,False,False),
    "central":(.426,.59,.46,.34,.006,False,False),
    "series_high":(.943,.95,.89,.58,.002,False,False),
    "near_90_before_uncertainty":(.908,.945,.91,.54,.009,False,False),
    "missing_verification":(.943,.95,.89,.58,.130,False,False),
    "reported_accounts_overclaim":(.58,.72,.55,.33,.007,True,False),
    "uncovered_groups_retained":(.943,.95,.89,.58,.004,False,True),
    "matched_forms_likely_tie":(.57,.572,.55,.40,.006,False,False),
}
PSUS = 10
PEOPLE_PER_PSU = 36


@dataclass(frozen=True)
class Original:
    scenario: str
    label: str
    stratum: str
    psu: str
    age: str
    frame: str
    disability_accommodation: bool
    lower_income: bool
    renter_or_group: bool
    base_weight: float
    initial_response: bool
    assigned_followup_probability: float
    followup_selected: bool
    followup_response: bool
    reported_fleet: str
    audit_probability: float
    audit_selected: bool
    audit_usable: bool
    exact_fleet: bool
    verified_mobile: bool
    exact_single: bool
    exact_apps: bool

    @property
    def audit_labels(self):
        return self.exact_fleet,self.verified_mobile,self.exact_single,self.exact_apps,self.exact_fleet or self.exact_single or self.exact_apps

    def publish(self):
        r=vars(self).copy()
        for key in ("exact_fleet","verified_mobile","exact_single","exact_apps"):
            r[key]=r[key] if self.audit_usable else ""
        return r


def population(scenario):
    fleet,single,apps,own,missing,overclaim,no_coverage=SCENARIOS[scenario]
    rng=Random(31643)
    for ai,age in enumerate(AGES):
        for fj,ftype in enumerate(FRAME):
            weight=AGE_POP[ai]*FRAME_SHARE[ai][fj]/(PSUS*PEOPLE_PER_PSU)
            for psu in range(PSUS):
                cluster_shift=rng.uniform(-.027,.027)
                for i in range(PEOPLE_PER_PSU):
                    lower=rng.random()<(.28+.09*fj)
                    supports=rng.random()<(.11+.07*ai+.06*fj)
                    renter=fj==2 or rng.random()<(.52-.08*ai)
                    latent=rng.random()
                    age_effect=(.022,.011,-.003,-.027)[ai]
                    barriers=age_effect-(.024 if supports else 0)-(.019 if lower else 0)-(.031 if fj==2 else .013*fj)
                    combined=cluster_shift+barriers+.012
                    is_fleet=latent<fleet+combined
                    is_single=(latent if rng.random()<.66 else rng.random())<single+combined*.75
                    is_apps=(latent if rng.random()<.41 else rng.random())<apps+combined*.7
                    is_mobile=is_fleet and rng.random()<own
                    excluded=no_coverage and (fj==2 or (ai==3 and supports))
                    direct_response=rng.random()<(.84-.06*fj-.045*bool(supports)) and not excluded
                    followrate=.90 if fj==2 else .72
                    selected_follow=rng.random()<followrate and not direct_response
                    got_follow=rng.random()<(.985-.017*fj) and selected_follow and not excluded
                    response=direct_response or got_follow
                    reported=rng.random()<((.985 if is_fleet else .72) if overclaim else (.947 if is_fleet else .05))
                    report=("yes" if reported else "no") if response else ""
                    audit_rate=(.88 if fj==2 else .71 if reported else .65) if response else 0.
                    audit=rng.random()<audit_rate
                    usable=rng.random()>=missing and audit
                    yield Original(scenario,f"{ai}-{fj}-{psu}-{i}",f"{age}/{ftype}",f"{ai}-{fj}-{psu}",age,ftype,supports,lower,renter,weight,
                                   direct_response,followrate if not direct_response else 0.,selected_follow,got_follow,report,
                                   audit_rate,audit,usable,is_fleet,is_mobile,is_single,is_apps)


def compact_psus(originals):
    """Store totals by stratum and PSU so bootstrap can reweight both random follow-ups."""
    slices=defaultdict(lambda:defaultdict(float))
    for row in originals:
        area=slices[row.stratum,row.psu]
        phase="first" if row.initial_response else "followup"
        area[phase,"original"]+=row.base_weight
        if phase=="followup" and not row.followup_selected:
            continue
        phase_weight=row.base_weight if phase=="first" else row.base_weight/row.assigned_followup_probability
        area[phase,"selected"]+=phase_weight
        if not row.reported_fleet:
            area[phase,"nonresponse"]+=phase_weight
            continue
        key=(phase,row.reported_fleet)
        area[(*key,"reported")]+=phase_weight
        if row.audit_selected:
            audited=phase_weight/row.audit_probability
            area[(*key,"audit_selected")]+=audited
            if not row.audit_usable:
                area[(*key,"audit_missing")]+=audited
                continue
            for metric,passes in zip(METRICS,row.audit_labels):
                area[(*key,metric)]+=audited*passes
    by_stratum=defaultdict(list)
    for (stratum,_),values in slices.items():
        by_stratum[stratum].append(values)
    return by_stratum


def accumulate(strata):
    totals=dict.fromkeys(METRICS,0.)
    missing=denominator=naive=report_mass=0.
    for clusters in strata:
        a=defaultdict(float)
        for psu in clusters:
            for key,value in psu.items():
                a[key]+=value
        for phase in ("first","followup"):
            frame_weight=a[phase,"original"]
            denominator+=frame_weight
            selected=a[phase,"selected"]
            if not selected:
                missing+=frame_weight
                continue
            phase_cal=frame_weight/selected
            missing+=a[phase,"nonresponse"]*phase_cal
            for answer in ("yes","no"):
                key=phase,answer
                mass=a[(*key,"reported")]*phase_cal
                naive+=mass*(answer=="yes")
                report_mass+=mass
                audit=a[(*key,"audit_selected")]
                if not audit:
                    missing+=mass
                    continue
                correction=mass/audit
                missing+=a[(*key,"audit_missing")]*correction
                for name in METRICS:
                    totals[name]+=a[(*key,name)]*correction
    return {**{k:val/denominator for k,val in totals.items()},"unknown":missing/denominator,
            "reported_among_answers":naive/report_mass if report_mass else 0.}


def interval_status(low,high,t):
    if low>=t:
        return "verified_pass"
    if high<t:
        return "verified_below"
    return "unresolved"


def paired_status(low,high):
    if low>.05:
        return "fleet_leads"
    if high<-.05:
        return "matched_form_leads"
    if low>=-.05 and high<=.05:
        return "within_five_points"
    return "unresolved"


def replicate(originals, draws):
    groups=list(compact_psus(originals).values())
    pooled=accumulate(groups)
    rng=Random(34116)
    bootstrap=[accumulate([rng.choices(psus,k=len(psus)) for psus in groups]) for _ in range(draws)]
    lower_index=int(.05*draws)
    upper_index=draws-1-lower_index
    low={k:sorted(result[k] for result in bootstrap)[lower_index] for k in METRICS}
    high={k:min(1.,sorted(result[k]+result["unknown"] for result in bootstrap)[upper_index]) for k in METRICS}
    paired={}
    for other in ("single","apps"):
        paired[other]=(sorted(result["fleet"]-result[other]-result["unknown"] for result in bootstrap)[lower_index],
                       sorted(result["fleet"]-result[other]+result["unknown"] for result in bootstrap)[upper_index])
    return pooled,low,high,paired


def run():
    panels,qualified,comparison,subgroups=[],[],[],[]
    for scenario in SCENARIOS:
        originals=list(population(scenario))
        point,low,high,paired=replicate(originals,399)
        panels.extend(row.publish() for row in originals if scenario in {"central","series_high","missing_verification","uncovered_groups_retained"})
        for metric in METRICS:
            for threshold in (.25,.50,.80,.90):
                qualified.append({"case":scenario,"measure":metric,"lower_threshold":threshold,"original_people":len(originals),
                                  "audits_complete":sum(row.audit_usable for row in originals),
                                  "survey_claimed_fleet_among_answers":round(point["reported_among_answers"],7),
                                  "proven_weighted":round(point[metric],7),"unresolved_weighted":round(point["unknown"],7),
                                  "lower_one_sided_95":round(low[metric],7),"upper_one_sided_95":round(high[metric],7),
                                  "result":interval_status(low[metric],high[metric],threshold)})
        for other,(a,b) in paired.items():
            comparison.append({"case":scenario,"matched_form":other,"paired_lower":round(a,7),"paired_upper":round(b,7),"judgment":paired_status(a,b)})
        if scenario in {"central","series_high","uncovered_groups_retained"}:
            subsets={f"age:{value}":[r for r in originals if r.age==value] for value in AGES}
            subsets.update({f"residence:{value}":[r for r in originals if r.frame==value] for value in FRAME})
            subsets.update({k:[r for r in originals if getattr(r,k)] for k in ("disability_accommodation","lower_income","renter_or_group")})
            for name,records in subsets.items():
                p,l,h,_=replicate(records,199)
                subgroups.append({"case":scenario,"subgroup":name,"original_adults":len(records),"proven_fleet":round(p["fleet"],7),
                                  "unverified":round(p["unknown"],7),"lower_95_screen":round(l["fleet"],7),"upper_95_screen":round(h["fleet"],7)})
    return {"original_survey_examples":panels,"weighted_thresholds":qualified,"paired_architectures":comparison,"subgroup_screen":subgroups}
