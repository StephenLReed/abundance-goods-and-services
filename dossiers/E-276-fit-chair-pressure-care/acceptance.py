"""Evaluate pressure mapping, redistributive support, clinical benefit and ordinary delivery."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Technical:
    original_periods: int
    independent_setting_count: int
    predeclared_loaded_range_and_cases: bool
    held_out_people_devices_sites: bool
    masked_independent_reference_and_clustered_limits: bool
    accuracy_all_periods: float
    required_class_lower: tuple[float,...]
    median_normalized_pressure_error: float
    timely_authorized_actual_support: bool
    pressure_time_primary_reduction: float
    primary_improvement_lower: float
    alternate_material_regions_upper: float
    alternate_low_load_absolute_upper: float
    safe_shear_free_space_and_cutoff_review: bool
    fitted_passive_same_activity: bool
    comfort_improvement_lower: float
    clinically_meaningful_predeclared_comfort: bool
    contact_coverage_and_accuracy: tuple[tuple[float,float],...]
    original_minute_windows: int
    both_vitals_accurate_same_window: int
    valid_reference_under_movement_without_wearable: bool

    def mapping(self):
        return (self.original_periods>=100 and self.independent_setting_count>=2
                and self.predeclared_loaded_range_and_cases and self.held_out_people_devices_sites
                and self.masked_independent_reference_and_clustered_limits
                and self.accuracy_all_periods>=.90 and len(self.required_class_lower)>=3
                and min(self.required_class_lower)>=.85 and self.median_normalized_pressure_error<=.10)

    def dynamic(self):
        return (self.mapping() and self.timely_authorized_actual_support and self.fitted_passive_same_activity
                and self.pressure_time_primary_reduction>=.15 and self.primary_improvement_lower>0
                and self.alternate_material_regions_upper<=.10 and self.alternate_low_load_absolute_upper<=.02
                and self.safe_shear_free_space_and_cutoff_review)

    def expanded(self):
        return (self.dynamic() and len(self.contact_coverage_and_accuracy)==3 and all(
            coverage>=.80 and error<=limit
            for (coverage,error),limit in zip(self.contact_coverage_and_accuracy,(.15,.5,5))))

    def simultaneous_vitals(self):
        return (self.expanded() and self.original_minute_windows>0
                and .80*self.original_minute_windows<=self.both_vitals_accurate_same_window<=self.original_minute_windows
                and self.valid_reference_under_movement_without_wearable)


@dataclass(frozen=True)
class Clinical:
    first_stage_2_risk_control: float
    first_stage_2_risk_adaptive: float
    relative_improvement_lower: float
    occupied_ratio_lower: float
    harm_upper: tuple[tuple[str,float],...]
    randomized_multicenter_original_at_risk_cohort: bool
    appropriate_no_prior_injury_and_six_months: bool
    masked_audit_and_competing_death: bool
    optimized_fitted_static_and_equal_standard_care: bool
    retained_followup_and_adverse_sensitivity: bool
    independent_risk_and_safety_review: bool

    def safety(self):
        bounds=dict(self.harm_upper)
        return (len(bounds)==len(self.harm_upper) and {"fall","shear","thermal"}<=bounds.keys()
                and all(bounds[k]<=.01 for k in ("fall","shear","thermal")) and self.occupied_ratio_lower>=.90
                and self.independent_risk_and_safety_review)

    def passes(self):
        base,new=self.first_stage_2_risk_control,self.first_stage_2_risk_adaptive
        return (0<=new<=.75*base and 0<base<=1 and self.relative_improvement_lower>0
                and self.randomized_multicenter_original_at_risk_cohort
                and self.appropriate_no_prior_injury_and_six_months and self.masked_audit_and_competing_death
                and self.optimized_fitted_static_and_equal_standard_care and self.retained_followup_and_adverse_sensitivity
                and self.safety())


@dataclass(frozen=True)
class OfferedResident:
    identifier: str
    operator: str
    consecutive_lawful_offer: bool
    redundant_original_labels_cleared: bool
    independent_weeks_with_two_use_days: int
    ordinary_services_retained: bool

    def passes(self):
        return self.independent_weeks_with_two_use_days>=20 and self.ordinary_services_retained


def delivery(roster):
    original=roster[:100]
    groups={person.operator for person in original}
    return (len({p.identifier for p in original})==100 and len(groups)>=2
            and all(p.consecutive_lawful_offer and p.redundant_original_labels_cleared for p in original)
            and all(len(local)>=25 and sum(p.passes() for p in local)>=.80*len(local)
                    for local in (tuple(p for p in original if p.operator==group) for group in groups)))


def fitted_alternative(roster,clinical,contemporaneous_benchmark_risk,one_sided_excess,in_scope_pressure_redistribution):
    return (delivery(roster) and clinical.safety() and in_scope_pressure_redistribution
            and 0<contemporaneous_benchmark_risk<=1
            and one_sided_excess<=min(.01,.15*contemporaneous_benchmark_risk)
            and clinical.optimized_fitted_static_and_equal_standard_care
            and clinical.appropriate_no_prior_injury_and_six_months and clinical.masked_audit_and_competing_death
            and clinical.retained_followup_and_adverse_sensitivity)
