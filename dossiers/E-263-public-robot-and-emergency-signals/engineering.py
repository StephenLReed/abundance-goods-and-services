"""Public alert success, interpretation uncertainty and independent cost share."""

from math import sqrt


def coverage():
    for reach,render,understand in ((.95,.90,.90),(.98,.98,.95),(.99,.99,.98)):
        for primary,recover in ((.85,.20),(.85,.60),(.92,.75)):
            combined=primary+(1-primary)*recover
            yield dict(assumed_reach=reach,conditional_timely_render=render,conditional_understanding=understand,
                       correct_original_chain=round(reach*render*understand,5),primary_reach=primary,
                       backup_recovery_among_missed=recover,observed_combined_route_reach=round(combined,5),
                       combined_correct_original_chain=round(combined*render*understand,5))


def assurance():
    for successes,n in ((29,30),(90,100),(18,20),(20,24),(67,72),(138,144)):
        p=successes/n
        z=1.96
        lower=(p+z*z/(2*n)-z*sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)
        yield dict(original=n,successes=successes,observed=round(p,5),wilson95_lower=round(lower,5))


def proof_program():
    cost=(.22,.33,.44,.55,.68,.89,1.12,1.60,2.80,1.35)
    for case,cofunding,multiplier,qualified_end in (("central",.60,1,None),("high",.80,1,2035),
                                                   ("weak_municipal_support",.38,1,2035),
                                                   ("delayed_hardware",.60,1.12,2037)):
        present_gap=0
        for year,estimate in enumerate(cost,2028):
            release=qualified_end is not None and year>=qualified_end
            spend=estimate*multiplier*(.61 if year>=2035 and not release else 1)
            present_gap+=spend*(1-cofunding)/1.12**(year-2027)
            yield dict(case=case,calendar_year=year,exact_test_equipment_qualified=release,program_spend=round(spend*1e6),
                       assumption_partner_support=round(spend*cofunding*1e6),present_gap=round(present_gap*1e6))
