"""Verify recovery in the same original participants across distinct body systems."""

from dataclasses import dataclass
from datetime import date
from math import sqrt

CUTOFF=date(2036,9,30)


def anniversary(when,years):
    year=when.year+years
    if when.month==2 and when.day==29:
        try:
            return date(year,2,29)
        except ValueError:
            return date(year,2,28)
    return when.replace(year=year)


@dataclass(frozen=True)
class Domain:
    system: str
    baseline: float
    young_median: float
    young_sd: float
    young_quartile: float
    absolute_clinical_minimum: float

    def eligible(self):
        return (self.young_sd>0 and self.young_median-self.baseline>=.5*self.young_sd
                and self.absolute_clinical_minimum>0 and self.young_quartile<=self.young_median)

    def passes(self,value,scope):
        gap=self.young_median-self.baseline
        return (value-self.baseline>=max(.25*gap,self.absolute_clinical_minimum)
                and (scope!="young_quartile" or value>=self.young_quartile))


@dataclass(frozen=True)
class Visit:
    measured: date
    by_domain: tuple[float, ...]
    independent_validated_function: bool


@dataclass(frozen=True)
class Original:
    participant: str
    age: int
    started: date
    corroborated_repeated_eligible_baseline: bool
    original_arm: str
    remains_alive_and_observed: bool
    domains: tuple[Domain, ...]
    visits: tuple[Visit, ...]

    def passes(self,scope):
        if (not self.remains_alive_and_observed or not self.corroborated_repeated_eligible_baseline
                or not 55<=self.age<=79 or len(self.domains)!=3 or len({x.system for x in self.domains})!=3
                or not all(d.eligible() for d in self.domains)):
            return False
        selected=tuple(v for v in self.visits if self.started<v.measured<=CUTOFF
                       and v.independent_validated_function and len(v.by_domain)==len(self.domains))
        qualifying=[]
        for v in selected:
            good=[d.passes(x,scope) for d,x in zip(self.domains,v.by_domain)]
            if scope=="localized":
                eligible=good[0] and all(x>=d.baseline for d,x in zip(self.domains[1:],v.by_domain[1:]))
            else:
                eligible=all(good)
            if eligible:
                qualifying.append(v.measured)
        unique=sorted(set(qualifying))
        if len(unique)<2 or unique[-1]<anniversary(self.started,1):
            return False
        if scope!="young_quartile":
            return True
        verified=set(qualifying)
        return (unique[-1]>=anniversary(unique[0],3)
                and all(v.measured in verified and v.independent_validated_function
                        for v in self.visits if unique[0]<=v.measured<=CUTOFF))


@dataclass(frozen=True)
class Trial:
    operator: str
    treatment: str
    originals: tuple[Original,...]
    same_training_attention_and_standard_care: bool
    valid_independent_reference_age_20_through_24: bool
    clinically_independent_systems_and_masked_comparison: bool
    predeclared_safety_and_daily_function_met: bool
    serious_morbidity_function_margins_met: bool
    controlled_improvement_all_systems: bool
    controlled_prespecified_localized_benefit: bool
    earlier_e080_same_regimen_three_years: bool
    earlier_e080_delivery_same_regimen: bool
    substantive_mechanism: bool

    def scores(self,scope):
        treatment=tuple(p for p in self.originals if p.original_arm=="treatment")
        compare=tuple(p for p in self.originals if p.original_arm=="comparison")
        if not treatment or not compare:
            return 0,0,0
        p=sum(x.passes(scope) for x in treatment)/len(treatment)
        q=sum(x.passes(scope) for x in compare)/len(compare)
        # Illustrative equal-weight fixture. Registry analysis must use the prespecified cluster-adjusted interval.
        return p,q,p-q-1.6448536269514722*sqrt(p*(1-p)/len(treatment)+q*(1-q)/len(compare))

    def passes(self,scope):
        benefit=self.controlled_prespecified_localized_benefit if scope=="localized" else self.controlled_improvement_all_systems
        if not (self.same_training_attention_and_standard_care and self.valid_independent_reference_age_20_through_24
                and self.clinically_independent_systems_and_masked_comparison and self.predeclared_safety_and_daily_function_met
                and self.serious_morbidity_function_margins_met and benefit
                and (scope!="young_quartile" or self.earlier_e080_same_regimen_three_years)
                and len({p.participant for p in self.originals})==len(self.originals)
                and all(p.original_arm in {"treatment","comparison"} for p in self.originals)):
            return False
        fraction,_,effect=self.scores(scope)
        return fraction>=.50 and effect>.05


def replicated(trials,scope):
    qualifying=tuple(t for t in trials if t.passes(scope))
    for i,a in enumerate(qualifying):
        ids={p.participant for p in a.originals}
        for b in qualifying[i+1:]:
            if (a.treatment==b.treatment and a.operator!=b.operator
                    and ids.isdisjoint(p.participant for p in b.originals)):
                return (a,b)
    return ()
