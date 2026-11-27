"""Illustrate tested soil outcomes, cycle accumulation and product service economics."""

from itertools import product


def outcomes():
    for initial,left,transferred,color in product((5,10,25),(2,4,7),(0,1,2),(0,1,2)):
        if left+transferred<=initial:
            residual=(left+transferred)/initial
            yield dict(initial_retained_soil_mg=initial,residue_on_test_area_mg=left,
                       residue_transferred_elsewhere_mg=transferred,blinded_grade_improvement=color,
                       qualified_removal_and_color=residual<=.5 and color>=1,residual_fraction=round(residual,6))


def lifecycle():
    for strength,recur,cycles,washes,event_share,success in product(
            (.85,.92,.97),(0,.04,.08),(1,3,5),(12,24,52),(.15,.35,.55),(.75,.90)):
        yield dict(first_recovery_fraction=strength,further_fraction_lost_per_repair=recur,modeled_repairs=cycles,
                   retained_peak_fraction=round(strength*(1-recur)**(cycles-1),6),
                   original_wash_occasions=washes,eligible_only_soil_fraction=event_share,success=success,
                   garment_wash_occasions_avoided=round(washes*event_share*success,6))


def unit_cost():
    for blank,increment,lot,failure,returns,field in product(
            (28,42),(7,16,37),(12_000,55_000,185_000),(.04,.12,.25),(0.02,.08),(3,9)):
        net=lot*(1-failure)
        validated=(blank+increment)/(1-failure)+85000/net+returns*(blank+increment+field)+field
        yield dict(base_garment=blank,incremental_finish_or_repair=increment,annual_attempted_units=lot,
                   unusable_first_ship_fraction=failure,customer_return_fraction=returns,support_per_paid=field,
                   qualification_and_lot_assessment_per_paid=round(85000/net,6),
                   direct_cost_per_paid=round(validated,6))
