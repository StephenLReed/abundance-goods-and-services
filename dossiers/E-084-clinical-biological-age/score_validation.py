"""Paired discrimination, calibrated risk and clinical decision-use replay."""

from bisect import bisect_left, bisect_right
from math import exp, sqrt, log
from random import Random
from statistics import mean, stdev


ENDPOINTS=("loss_of_independent_function","major_age_related_event")


def risk(v):
    return 1/(1+exp(-v))


def auc_pair(rows, candidate):
    """Paired U-statistic scores for positive and negative subjects."""
    case=[r[candidate] for r in rows if r[0]]
    controls=[r[candidate] for r in rows if not r[0]]
    targets=sorted(case)
    others=sorted(controls)
    positive=[(bisect_left(others,p)+bisect_right(others,p))/(2*len(others)) for p in case]
    negative=[1-(bisect_left(targets,p)+bisect_right(targets,p))/(2*len(targets)) for p in controls]
    return mean(positive),positive,negative


def dispersion(values):
    return stdev(values)**2/len(values)


def test_gains(data):
    baseline, b_case,b_ctrl=auc_pair(data,1)
    updated, u_case,u_ctrl=auc_pair(data,2)
    var=sum(dispersion([a-b for a,b in zip(x,y,strict=True)]) for x,y in ((u_case,b_case),(u_ctrl,b_ctrl)))
    return baseline,updated,updated-baseline,updated-baseline-1.96*sqrt(var)


def compare_decisions(data, trigger):
    no_test=with_test=0
    paired=[]
    ratio=trigger/(1-trigger)
    for observed,a,b,*_ in data:
        weight=1 if observed else -ratio
        no_test+=(a>=trigger)*weight
        with_test+=(b>=trigger)*weight
        paired.append((int(b>=trigger)-int(a>=trigger))*weight)
    change=mean(paired)
    return no_test/len(data),with_test/len(data),change,change-1.96*sqrt(dispersion(paired))


def sample(cohort, plan, endpoint):
    rng=Random(cohort["seed"])
    for _ in range(cohort["size"]):
        age=rng.randrange(45,90)
        sex=rng.choice(("F","M"))
        comorbid=rng.random()<.28
        severity=rng.gauss(0,1)
        new_marker=rng.gauss(0,1)
        age_slope=.040 if endpoint==0 else .045
        baseline=-1.79+.14*endpoint+age_slope*(age-62)+.44*comorbid+.44*severity+.13*(sex=="M")+cohort["setting_shift"]
        true_risk=risk(baseline+(.83-.04*endpoint)*new_marker)
        outcome_draws=(rng.random(),rng.random())
        event=outcome_draws[endpoint]<true_risk
        conventional=risk(baseline+.08)
        correlation=plan["visibility_of_real_signal"]
        measured=correlation*new_marker+sqrt(1-correlation**2)*rng.gauss(0,1)
        if plan.get("identical_risk"):
            enhanced=conventional
        else:
            enhanced=risk(baseline+plan["risk_predictor_weight"]*measured+plan["score_shift"]+
                          plan.get("score_shift_for_oldest",0)*(age>=75))
        age_reference=62+(log(enhanced/(1-enhanced))+1.79-.14*endpoint)/age_slope if plan.get("identical_risk") else age+11.5*measured
        repeat_error=abs(rng.gauss(0,plan["repeat_sd"])*sqrt(2))
        yield ([int(event),conventional,enhanced,min(2,(age-45)//15),sex,int(comorbid),round(age_reference,3)],repeat_error)


def evaluate(profile, cohort_design, thresholds):
    evidence, readings = [], []
    for setting,cohort in cohort_design.items():
        if setting=="external_B" and not profile["external_validation"]:
            continue
        for j,endpoint in enumerate(ENDPOINTS):
            data,repeats=zip(*sample(cohort,profile,j),strict=True)
            b,c,delta,delta_lower=test_gains(data)
            obs=mean(r[0] for r in data)
            predicted=mean(r[2] for r in data)
            discrepancy=abs(obs-predicted)
            subgroup_error=[]
            for axis,groups in ((3,(0,1,2)),(4,("M","F")),(5,(0,1))):
                for group in groups:
                    selected=[r for r in data if r[axis]==group]
                    subgroup_error.append(abs(mean(r[2]-r[0] for r in selected)))
            ordered=sorted(data,key=lambda r:r[2])
            bins=[ordered[int(i*len(ordered)/10):int((i+1)*len(ordered)/10)] for i in range(10)]
            risk_bin_error=max(abs(mean(r[2]-r[0] for r in s)) for s in bins)
            p90_repeat=sorted(repeats)[int(.9*len(repeats))]
            calibrated=discrepancy<=thresholds["overall_calibration"] and max(subgroup_error)<=thresholds["stratum_calibration"] and risk_bin_error<=thresholds["risk_bin_calibration"]
            decision=[]
            for trigger in thresholds["decision_thresholds"]:
                old,new,increment,low=compare_decisions(data,trigger)
                decision.append(increment>=thresholds["net_benefit_gain"] and low>0)
                readings.append({"independent_site":setting,"clinical_outcome":endpoint,"risk_threshold":trigger,"usual_net_benefit":round(old,7),
                                 "age_model_net_benefit":round(new,7),"increment":round(increment,7),"increment_lower_95":round(low,7),
                                 "passes":decision[-1]})
            established=delta>=thresholds["auc_delta"] and delta_lower>0 and calibrated and all(decision) and p90_repeat<=thresholds["max_repeat_90_years"]
            evidence.append({"independent_site":setting,"clinical_outcome":endpoint,"participants":len(data),"events":sum(r[0] for r in data),
                             "usual_auc":round(b,7),"augmented_auc":round(c,7),"paired_auc_increase":round(delta,7),"lower_95_auc_increase":round(delta_lower,7),
                             "observed_risk":round(obs,7),"mean_projected_risk":round(predicted,7),"worst_subgroup_calibration_gap":round(max(subgroup_error),7),
                             "worst_decile_calibration_gap":round(risk_bin_error,7),"repeat_absolute_difference_p90_years":round(p90_repeat,7),
                             "median_risk_equivalent_reference_age":sorted(r[6] for r in data)[len(data)//2],
                             "calibration_pass":calibrated,"validation_statistics_pass":established})
    if not profile["years_output"] or not profile["broad_scope"]:
        status="below"
    elif not profile["external_validation"]:
        status="unresolved"
    else:
        status="passes" if all(r["validation_statistics_pass"] for r in evidence) else "below"
    return status,evidence,readings
