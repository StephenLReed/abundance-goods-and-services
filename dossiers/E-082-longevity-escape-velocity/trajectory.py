"""Paired-cohort prognosis, independent evidence gates and held-out sensitivities."""

from functools import cache
from random import Random
from statistics import mean

from mortality import hazards, recorded_remaining, survival, integrate_life


def inherited(spec):
    result={}
    for name, data in spec.items():
        result[name]={**result.get(data.get("inherit"),{}),**data}
    return result


@cache
def curves(age, alternative, vintage=2026):
    return tuple((hazards(age,birth=1976,sex=sex,alternative=alternative,vintage=vintage),
                  recorded_remaining(age,birth=1976,sex=sex,alternative=alternative,vintage=vintage)) for sex in "MF")


@cache
def no_new_evidence(age, alternative=2, vintage=2026):
    return mean(recorded for _,recorded in curves(age,alternative,vintage))


def assessed(age, alternative=2, *, coverage=0, reduction=0, floor=.002, duration=None, tail=.50, secondary=False):
    """Anchor method uses SSA e plus calculated gain; a second method integrates both curves."""
    def component(rates, reported):
        baseline=integrate_life(rates,tail_q=tail)
        if coverage==0 or reduction==0:
            return baseline if secondary else reported
        after=integrate_life(rates,tail_q=tail,reduction=reduction,floor=floor,duration=duration)
        return (baseline if secondary else reported)+coverage*(after-baseline)
    return mean(component(rates,reported) for rates,reported in curves(age,alternative))


def solve_reduction(age, required, coverage, floor=.002, duration=None):
    unrestricted=assessed(age,coverage=coverage,reduction=.9999,floor=floor,duration=duration)
    if unrestricted<required:
        return None
    lo,hi=0,10000
    while hi-lo>1:
        mid=(lo+hi)//2
        expected=assessed(age,coverage=coverage,reduction=mid/10000,floor=floor,duration=duration)
        if expected>=required:
            hi=mid
        else:
            lo=mid
    return hi/10000


def backsolve(ages, coverage, step, floor):
    initial=no_new_evidence(ages[0])
    return tuple(0 if i==0 else solve_reduction(age,initial+step*i,cov,floor)
                 for i,(age,cov) in enumerate(zip(ages,coverage,strict=True)))


def reference():
    for vintage, alternatives in ((2024,(2,)),(2026,(1,2,3))):
        for alternative in alternatives:
            for age in (50,57,58,59,60,65):
                m=recorded_remaining(age,birth=1976,sex="M",vintage=vintage,alternative=alternative)
                f=recorded_remaining(age,birth=1976,sex="F",vintage=vintage,alternative=alternative)
                yield {"vintage":vintage,"alternative":alternative,"age":age,"calendar_age_year":1976+age,
                       "male_remaining":m,"female_remaining":f,"equal_sex_remaining":round((m+f)/2,7),
                       "equal_sex_attained":round(age+(m+f)/2,7)}


def solve_endpoints():
    for coverage in (1,.82,.80,.50,.25):
        for floor in (0,.002):
            for required_change in (0,1.5,3):
                candidate=solve_reduction(60,no_new_evidence(57)+required_change,coverage,floor)
                yield {"coverage":coverage,"irreducible_floor":floor,"remaining_year_gain_target":required_change,
                       "required_per_treated_reduction":candidate}


def base_survivors(config, age):
    if age<50:
        raise ValueError("Age precedes the registered baseline")
    base=[survival(hazards(50,birth=1976,sex=sex),age-50) for sex in "MF"]
    return round(config["initial_baseline_members"]*mean(base))


def adjudicate(central, bounds, validation, threshold):
    lower,upper=bounds
    aging=[b-a for a,b in zip(central[:-1],central[1:],strict=True)]
    if min(aging)<-1e-9 or upper<threshold:
        return "below"
    if not validation or lower<threshold<=upper:
        return "unresolved"
    return "passes"


def compute(name, design, config, reductions, *, group=False):
    ages=config["comparison_ages"]
    coverage=design["group_coverage"] if group else design["coverage"]
    reductions=tuple(cut*design.get("applicable_hazard_fraction",1) for cut in reductions)
    if design.get("early_hazard_reduction"):
        reductions=(design["early_hazard_reduction"],*reductions[1:])
    floor=design["floor"]
    duration=None if group else design["duration"]
    secondary_shrink=design.get("secondary_shrink",1)
    central,alternate=[],[]
    for age, treated, reduction in zip(ages,coverage,reductions,strict=True):
        central.append(assessed(age,coverage=treated,reduction=reduction,floor=floor,duration=duration))
        alternate.append(assessed(age,coverage=treated,reduction=reduction*secondary_shrink,
                                  floor=floor,duration=duration,secondary=True))
    draws,second_draws=[],[]
    rng=Random(827609)
    for _ in range(1050):
        pathway=rng.choices((1,2,3),(.2,.6,.2))[0]
        tail=rng.triangular(.35,.65,.5)
        cut_error=rng.triangular(-design["uncertainty"],design["uncertainty"],0)
        cover_error=rng.triangular(-design["coverage_uncertainty"],design["coverage_uncertainty"],0)
        trial_a,trial_b=[],[]
        for age, reach, cut in zip(ages,coverage,reductions,strict=True):
            reach=min(1,max(0,reach+cover_error)) if reach else 0
            cut=min(.9999,max(0,cut+cut_error)) if cut else 0
            trial_a.append(assessed(age,pathway,coverage=reach,reduction=cut,floor=floor,duration=duration,tail=tail))
            trial_b.append(assessed(age,pathway,coverage=reach,reduction=cut*secondary_shrink,
                                    floor=floor,duration=duration,tail=tail,secondary=True))
        draws.append(trial_a[-1]-trial_a[0])
        second_draws.append(trial_b[-1]-trial_b[0])
    draws.sort()
    second_draws.sort()
    conservative=min(draws[105],second_draws[105]),max(draws[944],second_draws[944])
    validation=design["evidence"] and design.get("coverage_basis_verified",True)
    strict=adjudicate(central,conservative,validation,3)
    half_year=adjudicate(central,conservative,validation,1.5)
    flat=adjudicate(central,conservative,validation,0)
    scenario_change=central[-1]-central[0]
    result={"case":name,"group":"observed_treated_stratum" if group else "fixed_us_proxy",
            "separately_supported_evidence_fixture":validation,"observed_group_eligibility":design.get("group_eligibility") if group else "",
            "observed_group_recipients":design.get("group_completed") if group else "",
            "at_age_57_remaining":round(central[0],6),"at_age_60_remaining":round(central[-1],6),
            "remaining_years_change":round(scenario_change,6),"secondary_method_change":round(alternate[-1]-alternate[0],6),
            "estimated_attained_age_change":round(scenario_change+3,6),
            "primary_lower_80":round(draws[105],6),"primary_upper_80":round(draws[944],6),
            "secondary_lower_80":round(second_draws[105],6),"secondary_upper_80":round(second_draws[944],6),
            "conservative_lower_80":round(conservative[0],6),"conservative_upper_80":round(conservative[1],6),
            "no_intervening_central_decline":all(b>=a for a,b in zip(central[:-1],central[1:],strict=True)),
            "strict_plus_three_gate":strict,"half_year_per_year_gate":half_year,"plateau_gate":flat}
    rows=[]
    for i,(age,reach,cut,a,b) in enumerate(zip(ages,coverage,reductions,central,alternate,strict=True)):
        rows.append({"case":name,"group":result["group"],"year":1976+age,"age":age,"population_reference":config["initial_baseline_members"],
                     "baseline_survivor_proxy":base_survivors(config,age),"effective_coverage":reach,"modifiable_hazard_reduction":cut,
                     "expected_remaining_years":round(a,6),"expected_attained_age":round(age+a,6),"secondary_remaining":round(b,6),
                     "change_since_prior_year":round(a-central[i-1],6) if i else "",
                     "same_age_net_shift_vs_frozen_ssa":round(a-no_new_evidence(age),6)})
    return result,rows


def cost_reserve(config, final_coverage, scale):
    survivors=base_survivors(config,60)
    rates=[hazards(60,birth=1976,sex=sex) for sex in "MF"]
    for amount in (2000,4000,6500):
        for discount in (.025,.04,.06):
            costs=[]
            ten=[]
            for r in rates:
                factors=[survival(r,k,reduction=scale,floor=.002)/(1+discount)**k for k in range(1,81)]
                costs.append(amount*sum(factors))
                ten.append(amount*sum(factors[:10]))
            yield {"annual_real_treated_expense":amount,"discount":discount,"years_after_age_60_through_140":80,
                   "expected_cost_per_treated_survivor_after_60":round(mean(costs)),
                   "ten_year_portion_per_treated_survivor":round(mean(ten)),
                   "expected_cohort_cost_at_high_coverage":round(mean(costs)*survivors*final_coverage)}
