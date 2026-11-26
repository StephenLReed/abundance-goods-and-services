"""Rare-disease forecast, candidate dependence, recruitment and clinical-evidence sizing."""

from itertools import product
from math import ceil,sqrt
from statistics import NormalDist


def original_forecast():
    fields=("case","new_proof_and_access_pct","proof_pct","proof_no_access_pct","SOD1_qualified_pct","acute_liver_pct",
            "stabilization_ordered_pct","surrogate_or_support_ordered_pct","ordered_residual_pct",
            "early_E037_given_pct","later_or_absent_E037_given_pct","early_E037_and_clinical_access_pct",
            "E080_parent_pct","early_same_regimen_pct","syndrome_pct","literal_new_treatment_pct")
    for row in (
          ("slow",48.576776,65.637332,17.060556,3.493415,5.090957,37.592047,11.077077,2.754100,
           54.595571,48.058377,69.146099,.06560522,.00360829,.00016237,.000004676),
          ("central",85.461669,92.244908,6.783239,8.081625,12.542850,12.659050,1.710831,.168450,
           90.47266,84.471473,97.239956,.26561298,.03187356,.00254988,.000196341),
          ("rapid",98.350666,99.302626,.951960,18.578323,25.812716,1.551267,.094162,.003905,
           99.256604,97.884594,99.873014,1.11872194,.26849327,.04295892,.007517811)):
        yield dict(zip(fields,row))


def enrollment():
    for sites,patients,probability,target in product((12,20,36),(6,10),(.40,.55),(200,358)):
        arrivals=sites*patients*probability
        years=target/arrivals
        yield dict(independent_centers=sites,eligible_patients_per_center_per_year=patients,
                   consent_and_eligibility_enrollment_fraction=probability,trial_original_allocations_target=target,
                   independent_enrollments_per_year=round(arrivals,4),trial_accrual_years=round(years,4),
                   progressive_followup_after_last_accrual_years=round(years+1,4),
                   acute_followup_after_last_accrual_years=round(years+90/365,4))


def responder_shape():
    z=NormalDist().inv_cdf
    for current,new,missing in product((.25,),(.40,.50),(.05,.15,.25)):
        avg=(current+new)/2
        n=(z(.975)*sqrt(2*avg*(1-avg))+z(.80)*sqrt(current*(1-current)+new*(1-new)))**2/(new-current)**2
        yield dict(baseline_responder_probability=current,alternative_responder_probability=new,
                   omitted_or_missing_fraction=missing,independent_analyzed_per_arm=ceil(n),
                   target_randomized_per_arm=ceil(ceil(n)/(1-missing)))


def portfolio():
    for n,p,shock in product((10,13,20,28),(.05,.10,.13),(0,.20,.40)):
        any_success=1-(1-p)**n
        yield dict(effective_independent_opportunities=n,preselected_per_opportunity_joint_success=p,
                   model_common_failure_probability=shock,chance_of_one_or_more=round(any_success*(1-shock),7))


def historical_trends(records):
    """Use only pre-2023 points to test predictions on a fixed 2023–25 holdout."""
    from math import exp,log
    from statistics import mean

    def regression(rows):
        mx=mean(x for x,_ in rows);my=mean(log(y) for _,y in rows)
        slope=sum((x-mx)*(log(y)-my) for x,y in rows)/sum((x-mx)**2 for x,_ in rows)
        return my-slope*mx,slope

    for start in (2010,2018,2020):
        subset=[(year,val) for year,val in records if year>=start]
        b,m=regression(subset)
        fit=regression([(year,val) for year,val in subset if year<=2022])
        holdout=mean(abs(log(y)-(fit[0]+fit[1]*x)) for x,y in subset if x>2022)
        yield dict(start_year=start,latest_full_fit=2025,loglinear_annual_change=round(exp(m)-1,6),
                   fixed_2023_25_holdout_mean_abs_log_error=round(holdout,6),
                   naive_2036_count_not_qualified_treatments=round(exp(b+m*2036),3))
