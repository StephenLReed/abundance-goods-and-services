"""WBGT arithmetic and exact matched original-weight exposure replay."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product


def wbgt(natural_wet,globe,shielded_dry,solar):
    return Fraction(7,10)*natural_wet+(Fraction(2,10)*globe+Fraction(1,10)*shielded_dry
                                       if solar else Fraction(3,10)*globe)


@dataclass(frozen=True)
class Window:
    weight: Fraction
    baseline: Fraction | None
    treated: Fraction | None
    independently_justified_baseline_low: Fraction | None = None
    independently_justified_treated_high: Fraction | None = None


def sensitivity(windows, threshold=30):
    windows=list(windows)
    if not windows or any(r.weight<=0 for r in windows):
        raise ValueError("Retain the original positive location-time weights.")
    amount=sum(r.weight for r in windows)
    original_high=sum(r.weight for r in windows if r.baseline is not None and r.baseline>=threshold)
    adverse_high=sum(r.weight for r in windows if r.treated is None or r.treated>=threshold)
    complete=[r for r in windows if r.baseline is not None and r.treated is not None]
    complete_weight=sum(r.weight for r in complete)
    paired_delta=sum(r.weight*(r.baseline-r.treated) for r in complete)
    high_baseline_complete=sum(r.weight for r in complete if r.baseline>=threshold)
    high_treatment_complete=sum(r.weight for r in complete if r.treated>=threshold)
    known_high_in_incomplete=sum(r.weight for r in windows if (r.baseline is None)!=(r.treated is None)
                                 and (r.treated if r.baseline is None else r.baseline)>=threshold)
    null_high_baseline=high_baseline_complete+known_high_in_incomplete
    adverse=[]
    for r in windows:
        lo=r.baseline if r.baseline is not None else r.independently_justified_baseline_low
        hi=r.treated if r.treated is not None else r.independently_justified_treated_high
        if lo is None or hi is None:
            adverse=None
            break
        adverse.append(r.weight*(lo-hi))
    return dict(covered_original_share=Fraction(complete_weight,amount),
                complete_wbgt_drop=Fraction(paired_delta,complete_weight) if complete_weight else None,
                null_imputed_wbgt_drop=Fraction(paired_delta,amount),
                null_relative_burden_drop=Fraction(high_baseline_complete-high_treatment_complete,null_high_baseline)
                if null_high_baseline else None,
                adverse_wbgt_drop=Fraction(sum(adverse),amount) if adverse is not None else None,
                adverse_exposed_burden_share=Fraction(original_high,amount),
                adverse_treated_burden_share=Fraction(adverse_high,amount),
                adverse_relative_burden_drop=Fraction(original_high-adverse_high,original_high) if original_high else None,
                complete_relative_burden_drop=Fraction(high_baseline_complete-high_treatment_complete,high_baseline_complete)
                if high_baseline_complete else None)


def mist_grid():
    for globe_reduction,wet_increase,shade_wbgt in product((1,2,3,4,5),(-.3,0,.1,.3,.5,.8),(28,29.7,31,33.05,35)):
        improvement=.3*globe_reduction-.7*wet_increase
        yield dict(globe_reduction_c=globe_reduction,natural_wet_bulb_increase_c=wet_increase,
                   original_shade_wbgt_c=shade_wbgt,indicated_mist_wbgt_c=round(shade_wbgt-improvement,4),
                   incremental_wbgt_drop_c=round(improvement,4),incremental_arithmetic_floor=round(improvement,4)>=.5)
