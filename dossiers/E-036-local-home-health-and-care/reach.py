"""Synthetic affected-adult adoption replay with original plan and custody linkage."""

from collections import defaultdict
from dataclasses import dataclass, replace
from random import Random

SETTINGS={
    "base":(.028,.25,.016,False),
    "central":(.086,.40,.018,False),
    "canon_high":(.832,.90,.008,False),
    "near_margin":(.21,.49,.034,False),
    "custody_access_missing":(.30,.56,.43,False),
    "accounts_overstate_linked_care":(.073,.40,.017,True),
}
WEIGHTS=(.125,.097,.105,.081,.156,.120,.178,.138)


@dataclass(frozen=True)
class Original:
    scenario: str
    adult: str
    stratum: int
    cluster: str
    original_eligible_plan: bool
    later_plan_held: bool
    weight: float
    preliminary: str
    audit_probability: float
    audit_selected: bool
    usable_independent_audit: bool
    first_care_week: int
    second_care_week: int
    timely_both: bool
    needed_referred_or_escalation: bool
    corroborated_needed_pathway: bool
    both_episodes_same_qualified_service: bool
    authorized_raw_local: bool
    all_home_medical_content_local: bool

    @property
    def verified_broad(self):
        return (
            self.original_eligible_plan
            and 0 < self.first_care_week < self.second_care_week <= 13
            and self.timely_both and self.corroborated_needed_pathway and self.both_episodes_same_qualified_service and self.authorized_raw_local
        )

    @property
    def verified_strict(self):
        return self.verified_broad and self.all_home_medical_content_local

    def publish(self):
        data=vars(self).copy()
        for key in ("first_care_week","second_care_week","timely_both","needed_referred_or_escalation","both_episodes_same_qualified_service",
                    "corroborated_needed_pathway","authorized_raw_local","all_home_medical_content_local"):
            data[key]=data[key] if self.usable_independent_audit else ""
        data.update({k:getattr(self,k) if self.usable_independent_audit else "" for k in ("verified_broad","verified_strict")})
        return data


def population(scenario):
    broad,among,missing,overclaim=SETTINGS[scenario]
    rng=Random(564638)
    for s,weight in enumerate(WEIGHTS):
        for p in range(8):
            cluster=rng.uniform(-.02,.02)
            for i in range(64):
                pass_broad=rng.random()<broad+cluster
                pass_strict=pass_broad and rng.random()<among
                needed=rng.random()<.21
                fulfilled=not needed or pass_broad or rng.random()<.48
                cadence=(4,9) if pass_broad else rng.choice(((0,0),(5,5),(2,7),(2,0)))
                on_time=pass_broad or rng.random()<.55
                paused=(not pass_broad) and rng.random()<.15
                in_home=pass_broad or rng.random()<.62
                # Synthetic nonqualifiers always fail at least one independent component.
                if not pass_broad and cadence[0]<cadence[1] and on_time and fulfilled and in_home:
                    cadence=(cadence[0],cadence[0])
                responded=rng.random()<.92-.028*(s%2)
                claimed=rng.random()<(.965 if pass_broad else .48 if overclaim else .039)
                response=("yes" if claimed else "no") if responded else "unreached"
                chance={"yes":.72,"no":.59,"unreached":.81}[response]
                selected=rng.random()<chance
                usable=selected and rng.random()>=missing+(0 if responded else .13)
                yield Original(scenario,f"{s}-{p}-{i}",s,f"{s}-{p}",True,paused,weight/512,response,chance,
                               selected,usable,*cadence,on_time,needed,fulfilled,pass_broad or i%3==0,in_home,pass_strict)


def by_stratum(rows):
    groups=defaultdict(lambda:defaultdict(float))
    for row in rows:
        g=groups[row.stratum,row.cluster]
        k=row.preliminary
        g[k,"original"]+=row.weight
        if row.audit_selected:
            w=row.weight/row.audit_probability
            g[k,"audits"]+=w
            g[k,"unresolved"]+=w*(not row.usable_independent_audit)
            g[k,"broad"]+=w*(row.usable_independent_audit and row.verified_broad)
            g[k,"strict"]+=w*(row.usable_independent_audit and row.verified_strict)
    strata=defaultdict(list)
    for (s,p),g in groups.items():
        strata[s].append(g)
    return list(strata.values())


def estimate(strata):
    original=known_broad=known_strict=unknown=reports=reported_yes=0.
    for group in strata:
        sample=defaultdict(float)
        for g in group:
            for key,mass in g.items():
                sample[key]+=mass
        for part in ("yes","no","unreached"):
            baseline=sample[part,"original"]
            original+=baseline
            reports+=baseline*(part!="unreached")
            reported_yes+=baseline*(part=="yes")
            if not sample[part,"audits"]:
                unknown+=baseline
                continue
            scale=baseline/sample[part,"audits"]
            known_broad+=scale*sample[part,"broad"]
            known_strict+=scale*sample[part,"strict"]
            unknown+=scale*sample[part,"unresolved"]
    return known_broad/original,known_strict/original,unknown/original,reported_yes/reports


def scope_examples():
    enrolled=Original("synthetic_fixture","adult-1",0,"P0",True,False,1.,"yes",1.,True,True,
                     2,7,True,True,True,True,True,True)
    for kind,data,strict,broad in (
        ("original_plan_and_two_weeks",enrolled,True,True),
        ("later_hold_after_two_eligible_visits",replace(enrolled,later_plan_held=True),True,True),
        ("both_claims_same_week",replace(enrolled,second_care_week=2),False,False),
        ("different_service_contracts",replace(enrolled,both_episodes_same_qualified_service=False),False,False),
        ("no_active_plan_at_original_start",replace(enrolled,original_eligible_plan=False),False,False),
        ("third_party_referral_unconfirmed",replace(enrolled,corroborated_needed_pathway=False),False,False),
        ("approved_narrow_summary",replace(enrolled,all_home_medical_content_local=False),False,True),
        ("home_raw_appears_in_external_chart",replace(enrolled,authorized_raw_local=False),False,False),
    ):
        assert (data.verified_strict,data.verified_broad)==(strict,broad)
        yield {"fixture":kind,"strict":strict,"raw_local":broad,"passes_expected_behavior":True}


def survey():
    output=[]
    samples=[]
    for case in SETTINGS:
        rows=list(population(case))
        strata=by_stratum(rows)
        points=estimate(strata)
        rng=Random(42762)
        sims=[estimate([rng.choices(group,k=len(group)) for group in strata]) for _ in range(399)]
        for i,label in enumerate(("raw_local_authorized_summary","strict_local")):
            lower=sorted(x[i] for x in sims)[19]
            upper=sorted(x[i]+x[2] for x in sims)[379]
            output.append({"scenario":case,"measured_path":label,"original_active_plan_adults":len(rows),
                           "usable_audits":sum(r.usable_independent_audit for r in rows),
                           "self_reports_yes_when_reached":round(points[3],8),"weighted_proven_share":round(points[i],8),
                           "weighted_unresolved":round(points[2],8),"lower_95_one_sided":round(lower,8),
                           "upper_95_one_sided":round(min(upper,1.),8),
                           "national_10_percent":"passed" if lower>=.10 else "below" if upper<.10 else "unresolved"})
        if case in {"central","canon_high","near_margin","custody_access_missing"}:
            samples.extend(r.publish() for r in rows)
    return {"national_verification":output,"original_national_patients":samples,"national_scope_controls":list(scope_examples())}
