"""Household probability-frame replay. All residence profiles and results are synthetic."""

from collections import defaultdict
from dataclasses import dataclass
from random import Random

DISTRIBUTION=((.15,.060),(.188,.078),(.214,.108),(.137,.065))
SETTINGS={
    "base_conservative":(.31,.155,.56,.92,.014,False,False),
    "central_planning":(.53,.205,.69,.94,.014,False,False),
    "depicted_high_complete":(.80,.34,.85,.96,.008,False,False),
    "nominal_10_near_threshold":(.62,.223,.777,.939,.018,False,False),
    "same_high_with_missing_readback":(.80,.34,.85,.96,.63,False,False),
    "self_report_claims_both_but_link_missing":(.76,.20,.70,.61,.017,True,False),
    "undercovered_renters":(.80,.34,.85,.96,.22,False,True),
}


@dataclass(frozen=True)
class OriginalHome:
    scenario: str
    original_household: str
    stratum: str
    psu: str
    region: str
    tenure: str
    occupied_weight: float
    initial_response: bool
    random_recontact_probability: float
    recontact_selected: bool
    recontact_response: bool
    known_eligible: str
    reported_joint: str
    audit_probability: float
    audit_selected: bool
    usable_audit: bool
    paid_enabled: bool
    bona_fide_member_decision: bool
    four_distinct_guest_days: bool
    observed_scope_and_two_participants: bool

    @property
    def qualified(self):
        return self.paid_enabled and self.bona_fide_member_decision and self.four_distinct_guest_days and self.observed_scope_and_two_participants

    def public(self):
        r=vars(self).copy()
        for key in ("paid_enabled","bona_fide_member_decision","four_distinct_guest_days","observed_scope_and_two_participants"):
            r[key]=r[key] if self.usable_audit else ""
        r["independently_joined_exact"]=self.qualified if self.usable_audit else ""
        return r


def sample(label, settings):
    install,decision,days,scope,gap,overclaim,coverage_failure=settings
    rng=Random(844635)
    for n in range(4):
        for r,tenure in enumerate(("owner","renter")):
            region=("NE","MW","South","West")[n]
            stratum=f"{region}/{tenure}"
            for p in range(10):
                area_change=rng.uniform(-.031,.031)
                for i in range(50):
                    eligible=rng.random()<(.696-.093*r+.011*n)
                    adjustment=area_change-.024*r+.003*n
                    installed=rng.random()<install+adjustment
                    accepted=rng.random()<decision
                    four_days=rng.random()<days
                    protected=rng.random()<scope
                    true_joint=eligible and installed and accepted and four_days and protected
                    unreachable=coverage_failure and r==1 and rng.random()<.53
                    first=rng.random()<(.85-.079*r) and not unreachable
                    chance=.77 if r else .71
                    selected=not first and rng.random()<chance
                    second=selected and rng.random()<(.971-.03*r) and not unreachable
                    contact=first or second
                    ran_known=rng.random()
                    roster_known=contact or (ran_known<.46 and not unreachable)
                    roster=("eligible" if eligible else "ineligible") if roster_known else ""
                    claim=rng.random()<(.96 if true_joint else .43 if overclaim and installed else .052)
                    answer=("yes" if claim else "no") if contact and eligible else ""
                    audit_rate=(.76 if claim else .58) if answer else 0.
                    audit=rng.random()<audit_rate
                    usable=audit and rng.random()>=gap
                    yield OriginalHome(label,f"{n}-{r}-{p}-{i}",stratum,f"{n}-{r}-{p}",region,tenure,
                                       DISTRIBUTION[n][r]/500,first,0 if first else chance,selected,second,roster,
                                       answer,audit_rate,audit,usable,installed,accepted,four_days,protected)


def strata_totals(originals):
    clustered=defaultdict(lambda:defaultdict(float))
    for h in originals:
        a=clustered[h.stratum,h.psu]
        phase="initial" if h.initial_response else "followup"
        a[phase,"original"]+=h.occupied_weight
        if phase=="followup" and not h.recontact_selected:
            continue
        weight=h.occupied_weight if phase=="initial" else h.occupied_weight/h.random_recontact_probability
        a[phase,"selected"]+=weight
        if not h.known_eligible:
            a[phase,"roster_unknown"]+=weight
        if h.known_eligible!="eligible":
            continue
        a[phase,"eligible"]+=weight
        if not h.reported_joint:
            a[phase,"outcome_skip"]+=weight
            continue
        k=phase,h.reported_joint
        a[(*k,"response")]+=weight
        if not h.audit_selected:
            continue
        allocation=weight/h.audit_probability
        a[(*k,"audit")]+=allocation
        if not h.usable_audit:
            a[(*k,"unusable")]+=allocation
        elif h.qualified:
            a[(*k,"joined")]+=allocation
    grouped=defaultdict(list)
    for (stratum,_),a in clustered.items():
        grouped[stratum].append(a)
    return list(grouped.values())


def estimate(strata):
    eligible=unknown_roster=unknown_joint=verified=raw_yes=raw_response=0.
    for group in strata:
        a=defaultdict(float)
        for cells in group:
            for k,v in cells.items():
                a[k]+=v
        for phase in ("initial","followup"):
            assigned=a[phase,"original"]
            sample_weight=a[phase,"selected"]
            if not sample_weight:
                unknown_roster+=assigned
                continue
            scale=assigned/sample_weight
            eligible+=scale*a[phase,"eligible"]
            unknown_roster+=scale*a[phase,"roster_unknown"]
            unknown_joint+=scale*a[phase,"outcome_skip"]
            for answer in ("yes","no"):
                k=phase,answer
                shares=scale*a[(*k,"response")]
                raw_yes+=shares*(answer=="yes")
                raw_response+=shares
                audits=a[(*k,"audit")]
                if not audits:
                    unknown_joint+=shares
                    continue
                audit_calibration=shares/audits
                verified+=audit_calibration*a[(*k,"joined")]
                unknown_joint+=audit_calibration*a[(*k,"unusable")]
    upper_denom=eligible+unknown_roster
    return {"lower_point":verified/upper_denom,"upper_point":min(1.,(verified+unknown_joint+unknown_roster)/upper_denom),
            "known_eligible_original_mass":eligible,"eligibility_unresolved_mass":unknown_roster,
            "outcomes_unresolved_given_eligibility_mass":unknown_joint,
            "raw_self_report_among_eligible_respondents":raw_yes/raw_response}


def summarize(label, originals, level="all"):
    strata=strata_totals(originals)
    point=estimate(strata)
    rng=Random(9112)
    n=399 if level=="all" else 199
    samples=[estimate([rng.choices(group,k=len(group)) for group in strata]) for _ in range(n)]
    low=sorted(r["lower_point"] for r in samples)[int(.05*n)]
    high=sorted(r["upper_point"] for r in samples)[n-1-int(.05*n)]
    return {"scenario":label,"group":level,"original_occupied_sample_size":len(originals),
            "independent_audits":sum(h.usable_audit for h in originals),
            **{k:round(v,8) for k,v in point.items()},
            "conservative_95_lower":round(low,8),"conservative_95_upper":round(high,8),
            "national_tenth_reach_status":"qualified" if low>=.10 else "below" if high<.10 else "unresolved"}


def national_replay():
    data, outputs, segments=[],[],[]
    for scenario, config in SETTINGS.items():
        homes=list(sample(scenario,config))
        outputs.append(summarize(scenario,homes))
        if scenario in {"central_planning","depicted_high_complete","same_high_with_missing_readback","undercovered_renters"}:
            data.extend(h.public() for h in homes)
        if scenario in {"central_planning","depicted_high_complete","undercovered_renters"}:
            for tenure in ("owner","renter"):
                segments.append(summarize(scenario,[h for h in homes if h.tenure==tenure],tenure))
    return {"national_original_examples":data,"national_gate":outputs,"national_tenure_screen":segments}
