"""Score nitrogen budgets and exact strict commercial implementation."""

from dataclasses import dataclass
from math import isfinite

from crop_contract import paid_market


@dataclass(frozen=True)
class FieldBalance:
    conventional_crop_application_lb: float
    conventional_apportioned_offseason_lb: float
    observed_total_applied_reactive_lb: float
    matched_optimized_baseline_reactive_lb: float
    independent_boundary_rotation_and_stock_verified: bool
    no_material_soil_depletion_through_following_season: bool
    all_imported_material_and_apportioned_history_verified: bool

    def near_total(self):
        amounts = (self.conventional_crop_application_lb, self.conventional_apportioned_offseason_lb,
                   self.observed_total_applied_reactive_lb, self.matched_optimized_baseline_reactive_lb)
        return (all(isfinite(x) and x >= 0 for x in amounts) and self.matched_optimized_baseline_reactive_lb > 0
                and self.conventional_crop_application_lb + self.conventional_apportioned_offseason_lb
                <= self.observed_total_applied_reactive_lb <= .10 * self.matched_optimized_baseline_reactive_lb
                and self.independent_boundary_rotation_and_stock_verified and self.no_material_soil_depletion_through_following_season
                and self.all_imported_material_and_apportioned_history_verified)

    def strict(self):
        return self.near_total() and self.conventional_crop_application_lb == self.conventional_apportioned_offseason_lb == 0


def strict_host(line, years, budgets, *, economic=False):
    return (line.nitrogen_strong(strict=True) and len(budgets) == 2 and set(budgets) == {2035, 2036}
            and all(b.strict() for b in budgets.values()) and paid_market(line, years, economics=economic))


def strict_conventional(years, budgets, independently_matched_managed_harvest_lower, exact_repeat_site_and_scope):
    return (exact_repeat_site_and_scope and independently_matched_managed_harvest_lower >= -.03
            and len(years) == 2 and {r.year for r in years} == {2035, 2036}
            and len({r.lineage for r in years}) == 1 and all(r.cleared() for r in years)
            and set(budgets) == {2035, 2036} and all(b.strict() for b in budgets.values()))
