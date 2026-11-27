"""Separate late-blight symptoms from accepted potato weight at delivery."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class DeliveryComparison:
    original_natural_pressure_site_years: int
    independent_regions: int
    observations_within_2033_36: bool
    matched_protection_blinded_grade_and_verified_disease: bool
    same_original_planting_and_counterfactual_weight_verified: bool
    control_loss_share: float
    candidate_loss_share: float
    absolute_loss_reduction_lower: float
    proportional_loss_reduction_lower: float
    buyer_grade_lower_change: float

    def qualifies(self):
        numbers = (self.control_loss_share, self.candidate_loss_share, self.absolute_loss_reduction_lower,
                   self.proportional_loss_reduction_lower, self.buyer_grade_lower_change)
        if not (all(isfinite(n) for n in numbers) and 0 < self.control_loss_share <= 1
                and 0 <= self.candidate_loss_share <= 1):
            return False
        gap = self.control_loss_share - self.candidate_loss_share
        share = gap / self.control_loss_share
        return (self.original_natural_pressure_site_years >= 12 and self.independent_regions >= 3
                and self.observations_within_2033_36 and self.matched_protection_blinded_grade_and_verified_disease
                and self.same_original_planting_and_counterfactual_weight_verified
                and gap >= .02 - 1e-12 and share >= .30 - 1e-12
                and 0 < self.absolute_loss_reduction_lower <= gap
                and 0 < self.proportional_loss_reduction_lower <= share
                and self.buyer_grade_lower_change >= -.03)
