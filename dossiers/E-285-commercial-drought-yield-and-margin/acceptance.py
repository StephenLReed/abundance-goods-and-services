"""Initial matched stress and measured per-acre margin gates."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Cohort:
    all_enrolled_site_years: int
    count_regions: int
    d1_site_years: int
    d2_or_more_site_years: int
    both_stress_classes_independently_observed_in_each_region: bool
    flowering_window_plant_water_and_grade_independently_matched: bool
    standing_population_including_failed_fields: bool
    pooled_marketable_grain_advantage: float
    pooled_market_yield_lower_bound: float
    pooled_incremental_margin_2026: float
    pooled_margin_lower_bound: float
    d2_margin_lower_bound: float

    def qualifies(self):
        values = (self.pooled_marketable_grain_advantage, self.pooled_market_yield_lower_bound,
                  self.pooled_incremental_margin_2026, self.pooled_margin_lower_bound, self.d2_margin_lower_bound)
        return (all(isfinite(x) for x in values) and self.all_enrolled_site_years >= 18 and self.count_regions >= 3
                and self.d1_site_years >= 6 and self.d2_or_more_site_years >= 6
                and self.d1_site_years+self.d2_or_more_site_years <= self.all_enrolled_site_years
                and self.both_stress_classes_independently_observed_in_each_region
                and self.flowering_window_plant_water_and_grade_independently_matched
                and self.standing_population_including_failed_fields
                and self.pooled_marketable_grain_advantage >= .05
                and 0 < self.pooled_market_yield_lower_bound <= self.pooled_marketable_grain_advantage
                and self.pooled_incremental_margin_2026 >= 15
                and 0 < self.pooled_margin_lower_bound <= self.pooled_incremental_margin_2026
                and self.d2_margin_lower_bound > 0)
