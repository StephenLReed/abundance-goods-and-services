"""Separate original SOC workers, paid hours and case-mix causal evidence."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Status=Literal["pass","fail","unresolved"]


@dataclass(frozen=True)
class Interval:
    lower: Fraction
    upper: Fraction

    def __post_init__(self):
        if self.lower>self.upper:
            raise ValueError("Supply ordered bounds.")


@dataclass(frozen=True)
class Employer:
    key: str
    original_adjustment_fte: Fraction
    original_staffing_or_hours_index: Fraction
    current_staffing_or_hours_index: Fraction
    comparable_claims_case_mix_service_and_reduced_labor_per_work_verified: bool
    independently_attributed_automation_lower: Fraction
    net_of_payroll_transfers_and_reclassifications: bool
    independently_frozen_preimplementation_unit: bool

    def passes(self):
        return (self.independently_frozen_preimplementation_unit and self.original_adjustment_fte>=250
                and 0<=self.current_staffing_or_hours_index<Fraction(4,5)*self.original_staffing_or_hours_index
                and self.comparable_claims_case_mix_service_and_reduced_labor_per_work_verified
                and self.net_of_payroll_transfers_and_reclassifications and self.independently_attributed_automation_lower>0)


@dataclass(frozen=True)
class Carrier:
    key: str
    eligible_distinct_premium_units: int
    repeat_ai_assist_on_original_eligible_cases: bool
    matched_time_reduction_lower: Fraction
    no_material_error_appeal_inequity_or_unexplained_delay: bool
    original_contested_high_value_cases: int
    actual_human_decisions_in_contested_or_high_value_cases: int

    def passes(self):
        return (self.eligible_distinct_premium_units>0 and self.repeat_ai_assist_on_original_eligible_cases
                and self.matched_time_reduction_lower>=Fraction(1,4) and self.no_material_error_appeal_inequity_or_unexplained_delay
                and 0<self.original_contested_high_value_cases
                and Fraction(1,2)<=Fraction(self.actual_human_decisions_in_contested_or_high_value_cases,self.original_contested_high_value_cases)<=1)


def raw_status(start,after,threshold) -> Status:
    retained=1-threshold
    if after.upper<=retained*start.lower:
        return "pass"
    if after.lower>retained*start.upper:
        return "fail"
    return "unresolved"


def score(*, official_national_scope_and_2033_base_or_compatible_bridge, comparison_vintage_through_september_2038,
          audit_net_of_demand_mix_transfers_and_scope_with_2033_weights,
          initial_jobs, endpoint_jobs, attributable_jobs, employers, original_employer_ids,
          insurer_audits, original_insurer_ids, nationwide_premiums_in_original_affected_lines):
    employers=list(employers)
    insurer_audits=list(insurer_audits)
    for rows,expected in ((employers,original_employer_ids),(insurer_audits,original_insurer_ids)):
        if len(rows)!=len(expected) or {r.key for r in rows}!=expected:
            raise ValueError("Retain the complete original carrier and employer frames.")
    if min(initial_jobs.lower,endpoint_jobs.lower)<0 or initial_jobs.lower<=0:
        raise ValueError("Use measured positive scoped job levels.")
    national=official_national_scope_and_2033_base_or_compatible_bridge and comparison_vintage_through_september_2038
    levels={f"loss_{p}":raw_status(initial_jobs,endpoint_jobs,Fraction(p,100)) if national else "unresolved" for p in (10,20,30)}
    amount_low=initial_jobs.lower-endpoint_jobs.upper
    amount_high=initial_jobs.upper-endpoint_jobs.lower
    main=levels["loss_20"]
    if main!="fail":
        if not national or not audit_net_of_demand_mix_transfers_and_scope_with_2033_weights:
            main="unresolved"
        elif 2*attributable_jobs.upper<amount_low:
            main="fail"
        elif 2*attributable_jobs.lower<amount_high:
            main="unresolved"
    if nationwide_premiums_in_original_affected_lines<=0 or sum(c.eligible_distinct_premium_units for c in insurer_audits)>nationwide_premiums_in_original_affected_lines:
        raise ValueError("Premium weights must be disjoint shares of the original affected lines.")
    qualifying=[c for c in insurer_audits if c.passes()]
    redesign=(national and 5*endpoint_jobs.lower>4*initial_jobs.upper and len(qualifying)>=10
              and 20*sum(c.eligible_distinct_premium_units for c in qualifying)>=3*nationwide_premiums_in_original_affected_lines)
    return dict(**levels,automation_caused_half_of_20pct=main,
                qualifying_employer_contractions=[r.key for r in employers if r.passes()],
                qualified_human_led_redesign=redesign)
