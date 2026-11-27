"""Score common continuity outcomes on the first independently observed incident."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FleetHour:
    offset: int
    original_expected_functions: int
    verified_lost: int
    independent_reliant_delivery_losses: int
    unknown: int

    def meets_failure(self):
        n = self.original_expected_functions
        return (n > 0 and 0 <= self.independent_reliant_delivery_losses <= self.verified_lost <= n
                and 0 <= self.unknown <= n - self.verified_lost
                and self.verified_lost >= .30 * n and self.independent_reliant_delivery_losses >= .10 * n)


@dataclass(frozen=True)
class Cohort:
    original_unique_people_due: int
    verified_late_or_missing_care: int
    unknown: int
    fixed_care_clocks_and_equivalent_alternatives_independently_audited: bool

    def valid(self):
        return (self.fixed_care_clocks_and_equivalent_alternatives_independently_audited
                and 0 <= self.verified_late_or_missing_care <= self.original_unique_people_due
                and 0 <= self.unknown <= self.original_unique_people_due - self.verified_late_or_missing_care)

    def misses_at_least_five(self, minimum):
        return (self.valid() and self.original_unique_people_due >= minimum
                and self.verified_late_or_missing_care >= .05 * self.original_unique_people_due)

    def continuity(self):
        return (self.valid() and self.original_unique_people_due >= 1000
                and self.verified_late_or_missing_care + self.unknown < .05 * self.original_unique_people_due)


@dataclass(frozen=True)
class Incident:
    same_frozen_area_and_first_actual_power_event_in_time: bool
    consistent_customer_accounts_without_power_continuously_four_hours: int
    external_orbital_scale_and_real_use_verified: bool
    original_fleet_accounts: int
    ordinary_orbital_function_share: float
    hour_bins: tuple[FleetHour, ...]
    care: Cohort
    verified_common_cause_and_crosswalk: bool
    independently_supported_material_service_dependency_at_utility: bool
    verified_essential_fleet_preserved_share: float
    patch_care: Cohort
    actual_approved_patch_delivery_in_same_care_cohort: bool

    def common(self):
        return (self.same_frozen_area_and_first_actual_power_event_in_time
                and self.consistent_customer_accounts_without_power_continuously_four_hours >= 25_000
                and self.external_orbital_scale_and_real_use_verified and self.original_fleet_accounts >= 1000
                and .20 <= self.ordinary_orbital_function_share <= 1
                and tuple(row.offset for row in self.hour_bins) == (0, 1, 2, 3)
                and all(row.meets_failure() for row in self.hour_bins)
                and self.verified_common_cause_and_crosswalk)

    def qualifies(self, *, utility=False, patch=False):
        return (self.common() and self.care.misses_at_least_five(1000)
                and (not utility or self.independently_supported_material_service_dependency_at_utility)
                and (not patch or self.actual_approved_patch_delivery_in_same_care_cohort
                     and self.patch_care.misses_at_least_five(100)
                     and self.patch_care.original_unique_people_due <= self.care.original_unique_people_due
                     and self.patch_care.verified_late_or_missing_care <= self.care.verified_late_or_missing_care))

    def preserved(self):
        return self.common() and self.care.continuity() and .50 <= self.verified_essential_fleet_preserved_share <= 1
