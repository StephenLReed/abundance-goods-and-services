"""Scenario algebra for claims-work demand, automation and transferred jobs."""

from itertools import product

BASELINE=376100


def job_levels(demand,covered,reduction,oversight,hours_ratio,scope_transfer=0):
    no_auto=BASELINE*demand/hours_ratio
    substantive=BASELINE*(demand*(1-covered*reduction)+oversight)/hours_ratio
    measured=substantive-scope_transfer
    return measured,no_auto,no_auto-substantive


def sensitivity():
    for demand,cover,drop,oversight,hours,other in product(
            (.76,.92,1.04,1.17),(.35,.6,.82),(.23,.40,.61),(.03,.05,.08),(.92,1,1.08),(0,6000,16000)):
        jobs,control,caused=job_levels(demand,cover,drop,oversight,hours,other)
        yield dict(underlying_demand_workload=demand,installed_labor_coverage=cover,gross_savings_on_covered=drop,
                   new_oversight_share=oversight,average_hours_per_job_ratio=hours,other_shifts_out_of_measured_occupation=other,
                   measured_jobs=round(jobs),matched_no_automation_jobs=round(control),supported_net_automation_loss=round(caused),
                   raw_20_loss=jobs<=.8*BASELINE,matched_20_and_attribution=jobs<=.8*BASELINE and 2*caused>=BASELINE-jobs)
