"""Physical workflow and independently funded field qualification."""
from math import ceil, comb, prod


def reliability():
    for label,stages in (("constrained",(.93,.92,.89,.97,.97)),("central",(.96,.96,.94,.98,.99)),
                         ("high",(.99,.985,.98,.995,.995))):
        complete=prod(stages)
        chance=sum(comb(30,k)*complete**k*(1-complete)**(30-k) for k in range(26,31))
        yield dict(case=label,localization=stages[0],access_and_parts=stages[1],physical=stages[2],
                   safe_return=stages[3],retention=stages[4],field_yield=round(complete,5),
                   pass_one_operator_independent=round(chance,5),pass_both_independent=round(chance**2,5))


def cohort_scale():
    for incidence in (.01,.025,.04):
        for full_yield in (.50,.60,.85):
            eligible=30/(incidence*90/365)
            yield dict(annual_eligible_incidence=incidence,retained_job_yield=full_yield,
                       assets_for_30_eligibles_expectation=ceil(eligible),
                       assets_for_30_retained_expectation=ceil(eligible/full_yield))


def screening():
    for prevalence in (.005,.02,.05):
        for specificity in (.95,.98,.99,.996):
            actual=10000*prevalence
            positives=actual*.90
            false=(10000-actual)*(1-specificity)
            yield dict(windows=10000,prevalence=prevalence,sensitivity=.9,specificity=specificity,
                       true_flags=round(positives,2),missed=round(actual-positives,2),false_flags=round(false,2),
                       precision=round(positives/(positives+false),5))


def qualification_budget():
    baseline=(.45,.73,1.10,1.55,2.10,2.75,3.40,4.20,5.50,3.50)
    for name,partner,released_year,mult in (("base",.40,None,1),("central",.56,None,1),
                                             ("depicted_high",.72,2035,1),("delay",.56,2037,1),
                                             ("high_overrun",.72,2035,1.35)):
        present_gap=0
        for year,cost in enumerate(baseline,2028):
            released=released_year is not None and year>=released_year
            spend=cost*(mult if released else (.62 if year>=2035 else 1))
            gap=spend*(1-partner)
            present_gap+=gap/1.12**(year-2027)
            yield dict(case=name,calendar_year=year,full_concealed_and_mains_qualification=released,
                       audited_field_program_cost=round(spend*1e6),assumed_partner_funding=round(spend*partner*1e6),
                       cumulative_discounted_gap=round(present_gap*1e6))


def field_cost():
    rows=(("professional_visit",295,55,0,59,39,.91),("guided_module",230,55,36,27,24,.87),
          ("qualified_autonomous_module",195,55,27,19,19,.94),("concealed_lab_transfer",440,95,66,73,83,.78))
    for name,price,part,hardware,staff,logistics,yield_rate in rows:
        cost=part+hardware+staff+logistics
        yield dict(service=name,retained_work_price=price,part_per_attempt=part,hardware_per_attempt=hardware,
                   staff_per_attempt=staff,logistics_and_recheck_per_attempt=logistics,retained_yield=yield_rate,
                   cost_per_original_attempt=cost,cost_per_retained_repair=round(cost/yield_rate,2),
                   retained_repair_contribution=round(price-cost/yield_rate,2))
