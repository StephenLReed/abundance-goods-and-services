"""Independent original fruit, production grade and U.S. channel claims."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Fruit:
    outside_curve_lower_cm: float
    straight_span_lower_cm: float
    maturity_and_original_intact_identity_verified: bool
    independent_blinded_matched_tasters: int
    sweetness_minus_ripe_control: float
    texture_minus_ripe_control: float
    whole_pulp_hard_seed_absence_verified: bool

    def qualifies(self, length=60.96, *, straight=False):
        return (isfinite(self.outside_curve_lower_cm) and self.outside_curve_lower_cm >= length
                and (not straight or isfinite(self.straight_span_lower_cm) and self.straight_span_lower_cm >= length)
                and self.maturity_and_original_intact_identity_verified and self.independent_blinded_matched_tasters >= 10
                and -1 <= self.sweetness_minus_ripe_control <= 8 and abs(self.texture_minus_ripe_control) <= 1
                and self.whole_pulp_hard_seed_absence_verified)


@dataclass(frozen=True)
class Cycle:
    site: str
    growing_cycle: str
    original_random_whole_fruits: int
    distinct_original_bunches: int
    full_grade_confirmed: int
    fruit_and_destructive_sample_link_preserved: bool


def recurring(cycles):
    sites = {c.site for c in cycles}
    periods = {c.growing_cycle for c in cycles}
    return (len(sites) >= 2 and len(periods) >= 2 and len(cycles) == len(sites)*len(periods)
            and len({(c.site,c.growing_cycle) for c in cycles}) == len(cycles)
            and all(c.original_random_whole_fruits >= 100 and c.distinct_original_bunches >= 10
                    and .10*c.original_random_whole_fruits <= c.full_grade_confirmed <= c.original_random_whole_fruits
                    and c.fruit_and_destructive_sample_link_preserved for c in cycles))


@dataclass(frozen=True)
class Distribution:
    distinct_distributors: int
    paid_restaurants_and_specialty_retailers: int
    distinct_markets: int
    general_grocers: int
    divisions: int
    screened_whole_sales_lower: int
    qualifying_window_weeks: tuple[int, int]
    original_availability_by_window: tuple[float, float]
    ordinary_retail_price_per_edible_kg_ratio: float
    independent_market_sampling_traceability_and_legal_supply: bool

    def qualifies(self, upstairs_recurring_grade, *, grocery=False):
        minimum_sales=100_000 if grocery else 10_000
        return (upstairs_recurring_grade and self.independent_market_sampling_traceability_and_legal_supply
                and self.distinct_distributors >= 2 and self.paid_restaurants_and_specialty_retailers >= 20
                and self.distinct_markets >= 3 and self.screened_whole_sales_lower >= minimum_sales
                and len(self.qualifying_window_weeks)==2 and min(self.qualifying_window_weeks)>=8
                and len(self.original_availability_by_window)==2 and all(.75<=v<=1 for v in self.original_availability_by_window)
                and (not grocery or self.general_grocers >= 100 and self.divisions >= 4
                     and 0 < self.ordinary_retail_price_per_edible_kg_ratio <= 2))


@dataclass(frozen=True)
class PeelVenue:
    venue: str
    original_exact_specimens: int
    one_connected_strip_count: int
    measured_mass_retention_vs_matched_hand: float
    independently_safe_and_same_original_specs: bool


def spiral(venues):
    return (len({v.venue for v in venues})>=2 and len({v.venue for v in venues})==len(venues)
            and all(v.independently_safe_and_same_original_specs and v.original_exact_specimens>=50
                    and .90*v.original_exact_specimens<=v.one_connected_strip_count<=v.original_exact_specimens
                    and v.measured_mass_retention_vs_matched_hand>=.95 for v in venues))
