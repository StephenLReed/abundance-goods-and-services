"""Independently score active robot households, rarity, income and visible identity."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import product

DISTANCES={5,10}
ANGLES={"front","side","rear"}


@dataclass(frozen=True)
class Use:
    day: date
    task_family: str
    independently_observed_robot_contributed: bool


@dataclass(frozen=True)
class ActiveUnit:
    household: str
    supplier: str
    unit: str
    paid_ordinary_household_two_arm_biped: bool
    uses: tuple[Use,...]
    deliberate_household_livery_observed: bool
    physical_marker_family: str | None
    physical_marker_installed_normally_visible: bool
    exact_permanent_black_panel_and_warm_white_rear_wrap_observed: bool

    def active(self):
        by=[x for x in self.uses if x.independently_observed_robot_contributed and x.day.year==2036
            and x.day.month==12 and x.task_family]
        distinct=sorted({x.day for x in by})
        spaced=[]
        for day in distinct:
            if not spaced or (day-spaced[-1]).days>=2:
                spaced.append(day)
        return (self.paid_ordinary_household_two_arm_biped and bool(self.unit)
                and len(spaced)>=3 and len({x.task_family for x in by})>=2)


@dataclass(frozen=True)
class VisualTrial:
    family: str
    covered_suppliers: frozenset[str]
    original_blinded_viewer_count: int
    verifiable_matched_marker_on_off_and_lighting: bool
    correct_robot_by_distance: dict[int,Fraction]
    correct_human_by_distance: dict[int,Fraction]
    original_distance_angle_results_reported: frozenset[tuple[int,str]]
    incremental_robot_recognition_at_ten_m: Fraction

    def passed(self):
        return (self.original_blinded_viewer_count>=100 and self.verifiable_matched_marker_on_off_and_lighting
                and set(self.correct_robot_by_distance)==DISTANCES and set(self.correct_human_by_distance)==DISTANCES
                and self.original_distance_angle_results_reported==set(product(DISTANCES,ANGLES))
                and all(Fraction(9,10)<=value<=1 for value in (
                    *self.correct_robot_by_distance.values(),*self.correct_human_by_distance.values()))
                and Fraction(1,10)<=self.incremental_robot_recognition_at_ten_m<=1)


@dataclass(frozen=True)
class PopulationEstimate:
    official_positive_scope_and_missing_sources_independently_verified: bool
    estimated_active_household_share: Fraction
    one_sided_active_share_lower95: Fraction
    one_sided_active_share_upper95: Fraction
    verified_top_decile_share_after_missing_income_adjustment: Fraction | None
    verified_first_year_premium_share_after_missing_price_adjustment: Fraction | None
    representative_prestige_motive_independently_observed: bool=False

    def __post_init__(self):
        if not 0<=self.one_sided_active_share_lower95<=self.estimated_active_household_share<=self.one_sided_active_share_upper95<=1:
            raise ValueError("Use a valid active household estimate and ordered confidence limits.")
        if any(p is not None and not 0<=p<=1 for p in (
            self.verified_top_decile_share_after_missing_income_adjustment,self.verified_first_year_premium_share_after_missing_price_adjustment)):
            raise ValueError("Use fractions from verified original buyers.")


def score(units, *, original_unit_ids, independent_suppliers, national_estimate, trials):
    units=list(units)
    trials=list(trials)
    if (len(units)!=len(original_unit_ids) or {x.unit for x in units}!=original_unit_ids
            or any(x.supplier not in independent_suppliers for x in units)
            or len({x.family for x in trials})!=len(trials)):
        raise ValueError("Preserve audited units and independently verified original suppliers and marker families.")
    active=[u for u in units if u.active()]
    homes={u.household for u in active}
    supplier_ids={u.supplier for u in active}
    pop=national_estimate
    market=len(homes)>=1000 and len(supplier_ids)>=2 and pop.official_positive_scope_and_missing_sources_independently_verified
    rare=market and pop.one_sided_active_share_upper95<Fraction(1,100)
    broad=market and pop.one_sided_active_share_lower95>=Fraction(1,100)
    income=pop.verified_top_decile_share_after_missing_income_adjustment
    price=pop.verified_first_year_premium_share_after_missing_price_adjustment
    luxe=rare and income is not None and income>=Fraction(1,2)
    premium=rare and price is not None and price>Fraction(1,2)
    individual=[u for u in active if u.deliberate_household_livery_observed]
    livery=(luxe and 10*len({u.household for u in individual})>=len(homes)
            and len({u.supplier for u in individual})>=2)

    def marker_units(trial):
        return [u for u in active if u.physical_marker_family==trial.family and u.physical_marker_installed_normally_visible
                and u.supplier in trial.covered_suppliers]

    common=[]
    brands=set()
    for trial in trials:
        using=marker_units(trial)
        suppliers={u.supplier for u in using}
        if not trial.passed():
            continue
        if len(suppliers)>=2 and 2*len(using)>len(active):
            common.append((trial,using,suppliers))
        if len(suppliers)==1 and 2*len(using)>sum(u.supplier in suppliers for u in active):
            brands.update(suppliers)
    exact=False
    for trial,using,suppliers in common:
        qualified={s for s in suppliers if
                   10*sum(u.supplier==s and u.exact_permanent_black_panel_and_warm_white_rear_wrap_observed for u in using)
                   >=9*sum(u.supplier==s for u in active)}
        exact|=len(qualified)>=2
    return dict(qualifying_market=market,rare=rare,broad=broad,prevalence_unresolved=market and not rare and not broad,
                rare_luxury=luxe,rare_premium_price=premium,livery=livery,rare_luxury_common_marker=bool(luxe and common),
                livery_and_common=bool(livery and common),livery_and_exact=bool(livery and exact),
                livery_exact_and_prestige=bool(livery and exact and pop.representative_prestige_motive_independently_observed),
                distinct_brand_markers_ordered=bool(luxe and not common and len(brands)>=2))
