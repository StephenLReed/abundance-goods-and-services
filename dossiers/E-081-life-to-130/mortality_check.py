"""Reference and stress tests for conditional age-50 survival of the 1986 cohort."""

from math import log
from statistics import mean

from mortality import hazards, recorded_remaining, median_remaining, survival, integrate_life


def reference():
    for vintage, alternatives in ((2024,(2,)),(2026,(1,2,3))):
        for alternative in alternatives:
            for sex in ("M","F"):
                scope={"birth":1986,"sex":sex,"vintage":vintage,"alternative":alternative}
                rates=hazards(50,**scope)
                for tail in (.35,.50,.65):
                    p=survival(rates,80,tail_q=tail)
                    yield {"vintage":vintage,"actuarial_alternative":alternative,"sex":sex,
                           "mean_attained_age_50_published":round(50+recorded_remaining(50,**scope),6),
                           "median_attained_age_50_reconstructed":round(50+median_remaining(rates,tail_q=tail),6),
                           "conditional_survival_to_100":round(survival(rates,50),10),"conditional_bound_survival_to_120":survival(rates),
                           "assumed_annual_death_probability_after_119":tail,"conditional_survival_to_130":p,
                           "all_hazard_proportional_cut_for_median_130":round(1-log(.50)/log(p),8)}


def mixture_survival(curves, coverage, reduction, floor, duration=None):
    def subject(rates):
        return (1-coverage)*survival(rates,80)+coverage*survival(rates,80,reduction=reduction,floor=floor,duration=duration)
    return mean(subject(r) for r in curves)


def requirement(curves, coverage, floor, duration=None):
    low,high=0,1
    if mixture_survival(curves,coverage,high,floor,duration)<.5:
        return None
    for _ in range(50):
        midpoint=(low+high)/2
        if mixture_survival(curves,coverage,midpoint,floor,duration)>=.5:
            high=midpoint
        else:
            low=midpoint
    return high


def thresholds():
    curves=[hazards(50,birth=1986,sex=sex) for sex in "MF"]
    for cover in (1,.90,.80,.50):
        for floor in (0,.002,.005,.0088):
            for duration in (None,20):
                point=requirement(curves,cover,floor,duration)
                yield {"coverage":cover,"irreducible_annual_hazard":floor,"duration":duration or "lifelong",
                       "necessary_per_treated_hazard_reduction":round(point,8) if point is not None else "",
                       "maximum_achievable_mixture_survival_age_130":round(mixture_survival(curves,cover,1,floor,duration),10)}


def medical_stress():
    curves=[hazards(50,birth=1986,sex=sex) for sex in "MF"]
    for name,cut,cover,floor,duration in (
        ("underlying_actuarial",0,0,.002,None),("moderate_gains",.15,.50,.002,20),
        ("sustained_large_effect",.45,.82,.002,None),("extreme_throughout_life",.98,.90,.002,None)
    ):
        p=mixture_survival(curves,cover,cut,floor,duration)
        years=mean((1-cover)*integrate_life(r)+cover*integrate_life(r,reduction=cut,floor=floor,duration=duration) for r in curves)
        yield {"scenario":name,"treated_population_fraction":cover,"treated_reduction":cut,
               "effect_duration":duration or "lifelong","risk_floor_hazard":floor,
               "equal_sex_mean_attained_age":round(50+years,6),"survival_age_130":p,"population_median_at_least_130":p>=.5}


def planning_horizons():
    for last_age in (90,95,105,120,130):
        years=last_age-65
        for annual_rate in (.00,.02,.04):
            value=30000*sum(1/(1+annual_rate)**i for i in range(1,years+1))
            yield {"retirement_age":65,"expense_horizon":last_age,"years":years,"real_rate":annual_rate,
                   "annual_expense_constant_2026":30000,"discounted_planning_resource":round(value)}
