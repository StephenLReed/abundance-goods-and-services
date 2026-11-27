"""Common original-region evidence and public service finance for pest dossiers."""

import csv
from dataclasses import dataclass
from itertools import product

ACTIVITY_YEARS = (2034, 2035, 2036)
PROPERTY_YEARS = (2035, 2036)
ACCOUNT_RAMP = (.07, .15, .27, .40, .56, .70, .84, .94, 1, 1.04)


@dataclass(frozen=True)
class District:
    key: str
    square_km: float
    residents: int
    prior_registration_comparable_controls_and_lawful_funded_service: bool

    def qualifies(self):
        return (self.square_km >= 2500 and self.residents >= 100_000
                and self.prior_registration_comparable_controls_and_lawful_funded_service)


@dataclass(frozen=True)
class AbundanceYear:
    year: int
    taxon: str
    district: str
    activity_upper_ratio: float
    original_area_verified_fraction: float
    original_resident_strata_verified_fraction: float
    unchanged_method_and_peak_and_shoulder_verified: bool
    minimum_qualified_stratum_observations: int
    subgroup_upper_ratios: tuple[float, ...]
    ordinary_zero_contact_lower: float

    def activity(self, threshold):
        return (0 <= self.activity_upper_ratio <= threshold
                and .90 <= self.original_area_verified_fraction <= 1
                and .90 <= self.original_resident_strata_verified_fraction <= 1
                and self.minimum_qualified_stratum_observations >= 30
                and self.unchanged_method_and_peak_and_shoulder_verified
                and (self.taxon != "mosquito" or bool(self.subgroup_upper_ratios))
                and all(0 <= ratio < 1.10 for ratio in self.subgroup_upper_ratios))

    def exposure(self):
        return .90 < self.ordinary_zero_contact_lower <= 1


@dataclass(frozen=True)
class RarityYear:
    year: int
    taxon: str
    district: str
    absolute_upper: float
    reduction_lower: float
    ascertainment_comparable_and_original_frame_preserved: bool

    def qualifies(self, ceiling):
        return (0 <= self.absolute_upper <= ceiling and .50 <= self.reduction_lower <= 1
                and self.ascertainment_comparable_and_original_frame_preserved)


def same_area_years(region, records, years, gate):
    return (region.qualifies() and len(records) == len(years) and {r.year for r in records} == set(years)
            and len({r.taxon for r in records}) == 1
            and all(r.district == region.key and gate(r) for r in records))


def load(directory, name):
    labels = {"case", "offer", "target_column"}
    with (directory / name).open(newline="") as stream:
        return [{k: v if k in labels else float(v) for k, v in r.items()} for r in csv.DictReader(stream)]


def public_cash(cases):
    """Cost, grant and local-budget requirement on original residents under continued operations."""
    for case, variant in product(cases, ("planned", "staffed", "downside")):
        stock = cumulative_gap = discounted = 0
        operating_population = case["regional_population"]
        for year, share in enumerate(ACCOUNT_RAMP, 2028):
            paid_population = round(operating_population * share)
            rate = case["operating_cost_per_resident"] * (1.18 if variant == "downside" else 1)
            if case["case"] == "high" and variant == "planned" and year >= 2034:
                rate *= .90
            operating = 330_000 + paid_population * rate
            target = paid_population * case["capital_rate"] * (1.24 if variant == "downside" else 1)
            investment = target - stock
            receipt = (operating + investment) * case["secured_budget_fraction"] * (.86 if variant == "downside" else 1)
            gap = operating + investment - receipt
            cumulative_gap += gap
            discounted += gap / 1.12 ** (year - 2027)
            stock = target
            yield dict(case=case["case"], variant=variant, year=year, covered_original_population=paid_population,
                       direct_operations=round(operating), year_investment=round(investment),
                       delivered_budget=round(receipt), unfunded_requirements=round(gap),
                       cumulative_gap=round(cumulative_gap), discounted_gap=round(discounted))
