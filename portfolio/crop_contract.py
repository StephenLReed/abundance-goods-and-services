"""Evaluate independently supplied crop evidence and grower market observations."""

from dataclasses import dataclass
from math import isfinite

TRAITS = ("nitrogen", "drought", "late_blight")


@dataclass(frozen=True)
class Evidence:
    trait: str
    lineage: str
    independently_managed_site_year_count: int
    regions: int
    seasons: int
    independently_matched_comparator_and_original_fields: bool
    trait_point: float
    trait_lower: float
    normal_yield_lower_relative: float
    synthetic_n_cut: float = 0
    reactive_n_cut: float = 0
    whole_plant_atmosphere_attribution_and_no_added_or_legacy_input: bool = False
    synthetics_and_conventional_mineral_n_zero_including_offseason: bool = False
    balanced_following_season_and_site_history_verified: bool = False
    attributable_to_plant_cells_independently_verified: bool = False
    matched_blight_peak_control: float = 0
    stipulated_disease_scope_and_independent_unselected_pressure: bool = False
    protected_grade_lower_difference: float = 0
    representative_matched_water_and_stage: bool = False
    separate_companion_input_attributed_noninferior: bool = False

    def field(self):
        if not (self.independently_managed_site_year_count >= 12 and self.regions >= 3 and self.seasons >= 3
                and self.independently_matched_comparator_and_original_fields and bool(self.lineage)
                and all(isfinite(x) for x in (self.trait_point, self.trait_lower, self.normal_yield_lower_relative))
                and self.normal_yield_lower_relative >= -.03 and 0 < self.trait_lower <= self.trait_point):
            return False
        if self.trait == "nitrogen":
            return (self.trait_point >= .20 and self.whole_plant_atmosphere_attribution_and_no_added_or_legacy_input
                    and .25 <= self.synthetic_n_cut <= 1 and .20 <= self.reactive_n_cut <= 1)
        if self.trait == "drought":
            return self.trait_point >= .05 and self.representative_matched_water_and_stage
        if self.trait == "late_blight":
            return (self.seasons >= 4 and self.trait_point >= .50 and self.matched_blight_peak_control >= .20
                    and self.stipulated_disease_scope_and_independent_unselected_pressure
                    and self.protected_grade_lower_difference >= -.03)
        return False

    def nitrogen_strong(self, strict=False, cell=False):
        return (self.trait == "nitrogen" and self.field()
                and (not cell or self.attributable_to_plant_cells_independently_verified)
                and (cell and not strict or self.reactive_n_cut >= .90
                     and self.balanced_following_season_and_site_history_verified)
                and (not strict or self.synthetics_and_conventional_mineral_n_zero_including_offseason))

    def input_alternative(self):
        return (self.trait == "nitrogen" and self.independently_managed_site_year_count >= 12
                and self.regions >= 3 and self.seasons >= 3
                and self.independently_matched_comparator_and_original_fields
                and self.separate_companion_input_attributed_noninferior and .10 <= self.reactive_n_cut <= 1
                and self.normal_yield_lower_relative >= -.03)


@dataclass(frozen=True)
class MarketYear:
    year: int
    lineage: str
    all_us_planted_acres: int
    covered_paid_acres_lower_bound: int
    independent_authorized_actual_scoped_planting: bool
    representative_unsubsidized_uninsured_margin_lower: float | None

    def cleared(self):
        return (self.independent_authorized_actual_scoped_planting and self.all_us_planted_acres > 0
                and .05 * self.all_us_planted_acres <= self.covered_paid_acres_lower_bound <= self.all_us_planted_acres)


def paid_market(line, years, *, economics=False, qualification=None):
    if qualification is None:
        qualification = line.field()
    return (qualification and len(years) == 2 and {y.year for y in years} == {2035, 2036}
            and all(y.lineage == line.lineage and y.cleared() for y in years)
            and (not economics or all(y.representative_unsubsidized_uninsured_margin_lower is not None
                                      and isfinite(y.representative_unsubsidized_uninsured_margin_lower)
                                      and y.representative_unsubsidized_uninsured_margin_lower >= 0 for y in years)))


def nitrogen_margin(premium, n_price, saved_n_lbs, grain_price, yield_bushels_delta=0, other_cost=0):
    return n_price * saved_n_lbs + grain_price * yield_bushels_delta - premium - other_cost


def drought_margin(premium, grain_price, qualifying_stress_frequency, incremental_bushels, other_cost=0):
    return grain_price * qualifying_stress_frequency * incremental_bushels - premium - other_cost


def blight_margin(premium, grade_adjusted_price, incremental_saleable_cwt, documented_avoided_protection, other_cost=0):
    return grade_adjusted_price * incremental_saleable_cwt + documented_avoided_protection - premium - other_cost


def same_maize_line(lines, market_years, verified_joint_or_sequential_stress, independently_matched_maize_blight):
    return (len(lines) == len(TRAITS) and {r.trait for r in lines} == set(TRAITS)
            and len({r.lineage for r in lines}) == 1 and independently_matched_maize_blight
            and verified_joint_or_sequential_stress and all(paid_market(line, market_years) for line in lines))
