"""Resolve original episode, system expenditure and causal attribution gates."""

from dataclasses import dataclass
from statistics import mean

BASE_YEARS = (2024, 2025)
AUDIT_YEARS = (2035, 2036)
CATEGORIES = {"exam", "medication"}


@dataclass(frozen=True)
class EpisodeStudy:
    category: str
    eligible_face_to_face_origins: int
    subsequent_home_episodes: int
    counterfactual_staff_minutes: float
    observed_staff_minutes_with_rescues: float
    matched_payer_and_allocated_cost_old: float
    matched_payer_and_allocated_cost_new: float
    cost_reduction_lower_onesided: float
    serious_excess_upper_onesided: float
    survival_delta_lower_onesided: float
    median_household_and_caregiver_delta_minutes: float
    independently_matched_and_approved: bool
    quality_and_risk_frozen: bool
    all_scheduled_originals_and_costs_included: bool
    attribution_documented: bool

    def passes(self):
        if not (0<self.eligible_face_to_face_origins and 0<=self.subsequent_home_episodes<=self.eligible_face_to_face_origins
                and self.counterfactual_staff_minutes>0 and self.observed_staff_minutes_with_rescues>=0
                and self.matched_payer_and_allocated_cost_old>0 and self.matched_payer_and_allocated_cost_new>=0
                and self.independently_matched_and_approved and self.quality_and_risk_frozen
                and self.all_scheduled_originals_and_costs_included and self.attribution_documented):
            return False
        return (self.subsequent_home_episodes>=.25*self.eligible_face_to_face_origins
                and self.observed_staff_minutes_with_rescues<=.75*self.counterfactual_staff_minutes
                and self.matched_payer_and_allocated_cost_new<=.85*self.matched_payer_and_allocated_cost_old
                and self.cost_reduction_lower_onesided>0
                and self.serious_excess_upper_onesided<=.01
                and self.survival_delta_lower_onesided>=-.005)


@dataclass(frozen=True)
class Expenditure:
    year: int
    cms_vintage: str
    all_payer_cash_nominal_us: float
    census_residents: int
    bea_implicit_gdp_deflator: float
    claimed_net_home_cash_2026_per_resident: float = 0
    matched_no_substitution_cash_2026_per_resident: float = 0

    def real2026_per_resident(self, deflator_2026):
        if not (self.all_payer_cash_nominal_us>0 and self.census_residents>0
                and self.bea_implicit_gdp_deflator>0 and deflator_2026>0):
            raise ValueError("Invalid population, accounts or deflator input")
        return self.all_payer_cash_nominal_us/self.census_residents * deflator_2026/self.bea_implicit_gdp_deflator


def local_passes(studies_by_year):
    return all(len(studies_by_year.get(year,()))==2
               and {s.category for s in studies_by_year[year]}==CATEGORIES
               and all(s.passes() for s in studies_by_year[year]) for year in AUDIT_YEARS)


def evaluate(studies_by_year, national, deflator_2026, unique_cost_ids_and_counterfactual_verified):
    years={n.year:n for n in national}
    if len(national)!=4 or set(years)!=set(BASE_YEARS+AUDIT_YEARS) or len({n.cms_vintage for n in national})!=1:
        raise ValueError("A matched four-year CMS vintage is required")
    baseline=mean(years[y].real2026_per_resident(deflator_2026) for y in BASE_YEARS)
    final=mean(years[y].real2026_per_resident(deflator_2026) for y in AUDIT_YEARS)
    savings=mean(years[y].claimed_net_home_cash_2026_per_resident for y in AUDIT_YEARS)
    counterfactual=mean(years[y].matched_no_substitution_cash_2026_per_resident for y in AUDIT_YEARS)
    reconciliation=all(
        abs(years[y].matched_no_substitution_cash_2026_per_resident
            - years[y].real2026_per_resident(deflator_2026)
            - years[y].claimed_net_home_cash_2026_per_resident)<.01 for y in AUDIT_YEARS)
    decline=baseline-final
    dual=local_passes(studies_by_year)
    system=(dual and decline>=.10*baseline and savings>=.50*decline and counterfactual>0
            and reconciliation and unique_cost_ids_and_counterfactual_verified)
    return dict(qualified_episode_groups=dual,baseline_per_capita=baseline,observed_final_per_capita=final,
                observed_decline_fraction=decline/baseline,attributed_real_per_capita=savings,
                attributed_share_of_observed_decline=savings/decline if decline>0 else 0,
                nationally_qualified=system)
