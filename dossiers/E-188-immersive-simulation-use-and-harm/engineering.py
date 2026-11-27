"""Illustrative independent risk, sizing and independent research program budgets."""

from itertools import product
from math import ceil, sqrt


def screening():
    for prevalence,sensitivity,specificity in product((.005,.01,.04),(.75,.85,.95),(.90,.95,.99)):
        tp=10000*prevalence*sensitivity
        fp=10000*(1-prevalence)*(1-specificity)
        yield dict(assumed_rate=prevalence,sensitivity=sensitivity,specificity=specificity,true_per_10000=round(tp,5),
                   false_per_10000=round(fp,5),positive_predictive_fraction=round(tp/(tp+fp),6))


def sizing():
    for p1,p2,effect,loss in product((.005,.50),(.01,.60),(1,1.4,2.1),(.10,.20,.32)):
        if (p1,p2) not in ((.005,.01),(.50,.60)):
            continue
        mean=(p1+p2)/2
        raw=(1.96*sqrt(2*mean*(1-mean))+.84162*sqrt(p1*(1-p1)+p2*(1-p2)))**2/(p2-p1)**2
        yield dict(comparator=p1,intervention_or_exposed=p2,independent_required_per_arm=ceil(raw),
                   design_effect=effect,loss_fraction=loss,enroll_per_arm=ceil(raw*effect/(1-loss)))


def study_budget():
    paths=(("low",.66,265,1.10,.50),("central",1,229,1.45,.63),("high_enrollment",1.52,213,1.9,.69))
    people=(750,1300,2100,3300,4800,6600,9000,12200,15100,17700)
    for name,scale,unit,governance,match in paths:
        cash=npv=0
        for idx,baseline in enumerate(people,1):
            cases=round(baseline*scale)
            expenses=governance*1e6*1.025**(idx-1)+unit*cases+174000*(idx>=4)
            partner=expenses*match
            out=expenses-partner
            cash+=out
            npv+=out/(1.12**idx)
            yield dict(case=name,year=2027+idx,consented_longitudinal_participants=cases,
                       annual_program_cost=round(expenses),expected_independent_payer_support=round(partner),
                       annual_unfunded=round(out),total_unfunded_to_date=round(cash),npv_of_unfunded_to_date=round(npv))
