"""Independent funding and station-use gates for a Venus development program."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Program:
    us_led_commercial_and_review_accepted: bool
    binding_development_capital_real_2026: int
    private_development_capital_real_2026: int
    actual_disbursement_real_2026: int
    published_or_independently_inspectable_plan_budget_and_authority_path: bool
    actual_funded_major_venus_risk_work: bool
    planned_people: int
    planned_cloud_days: int
    independently_plausible_atmospheric_and_safe_return_design: bool
    original_distinct_station_visit_ids: frozenset[str]
    station_hardware_or_life_support_work_material_and_verified: bool
    qualified_station_dispatch_interfaces: bool
    exact_external_800_km_shell_node_verified: bool

    def preliminary(self):
        return (self.us_led_commercial_and_review_accepted and self.binding_development_capital_real_2026 >= 500_000_000
                and .5 * self.binding_development_capital_real_2026 <= self.private_development_capital_real_2026
                <= self.binding_development_capital_real_2026
                and 200_000_000 <= self.actual_disbursement_real_2026 <= self.binding_development_capital_real_2026
                and self.published_or_independently_inspectable_plan_budget_and_authority_path
                and self.actual_funded_major_venus_risk_work and self.planned_people >= 2 and self.planned_cloud_days >= 30
                and self.independently_plausible_atmospheric_and_safe_return_design)

    def with_station(self, *, exact=False, dispatch=False):
        return (self.preliminary() and len(self.original_distinct_station_visit_ids) >= 2
                and self.station_hardware_or_life_support_work_material_and_verified
                and (not exact or self.exact_external_800_km_shell_node_verified)
                and (not dispatch or self.qualified_station_dispatch_interfaces))


@dataclass(frozen=True)
class Demonstration:
    approved_independent_material_free_flying_test_at_venus: bool
    funded_whole_mission_with_unallocated_reserves: bool
    accepted_independent_crew_safety_case_and_applicable_approvals: bool
    actual_earth_departure: bool
    demonstrated_people: int
    independently_verified_cloud_days: int
    eligible_crew_safely_returned_to_earth_by_cutoff: bool

    def ready(self):
        return (self.approved_independent_material_free_flying_test_at_venus
                and self.funded_whole_mission_with_unallocated_reserves
                and self.accepted_independent_crew_safety_case_and_applicable_approvals)

    def departs(self):
        return self.ready() and self.actual_earth_departure

    def completes(self):
        return (self.departs() and self.demonstrated_people >= 2 and self.independently_verified_cloud_days >= 30
                and self.eligible_crew_safely_returned_to_earth_by_cutoff)
