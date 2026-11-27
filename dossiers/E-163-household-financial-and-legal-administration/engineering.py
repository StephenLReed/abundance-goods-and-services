"""Sensitivity for regulated workflow quality, staffing and audit funding."""
from math import ceil, log, prod


def reliability():
    alternatives=(("stable_bill",(.99,.985,.995,.985)),("variable_matter",(.97,.95,.99,.96)),
                  ("professionally_assured",(.993,.995,.994,.991)))
    for name,stages in alternatives:
        yield dict(workflow=name,evidence_match=stages[0],authorization=stages[1],counterparty_accepts=stages[2],
                   reconciliation=stages[3],all_first_correct=round(prod(stages),6))


def assurance():
    for n in (200,800,5000,15000,29956,100000):
        yield dict(zero_defect_audit=n,upper_one_sided95=round(1-.05**(1/n),8),
                   expected_defects_in_120000_at_001pct=12,expected_defects_in_120000_at_01pct=120,
                   zero_defect_audit_for_bound_at_most_0001=ceil(log(.05)/log(1-.0001)))


def support_time():
    for name,cases,active,support,cost in (("routine",12,1.7,3,38),("professional",2,33,19,87),
                                         ("staff_managed_complex",2,55,34,87)):
        yield dict(case=name,orders_per_household=cases,household_minutes_per_order=active,
                   professional_or_support_minutes_per_order=support,assumed_burdened_hourly_cost=cost,
                   direct_staff_labor_per_household=round(cases*support*cost/60,2))


def independent_funding():
    amounts=(.38,.62,.92,1.25,1.60,2.05,2.65,3.40,5.10,2.80)
    for case,shares,mult,formal in (("central",.61,1,None),("high",.78,1,2035),
                                     ("legal_delay",.61,1,2037),("high_overrun",.78,1.30,2035)):
        present=0
        for year,planned in enumerate(amounts,2028):
            allowed=formal is not None and year>=formal
            spend=planned*(mult if allowed else (.66 if year>=2035 else 1))
            present+=spend*(1-shares)/1.12**(year-2027)
            yield dict(case=case,year=year,verified_named_legal_pilot_scope=allowed,oversight_cost=round(spend*1e6),
                       assumed_external_support=round(spend*shares*1e6),discounted_gap=round(present*1e6))
