"""Synthetic household access decisions and simultaneous E-007 diffusion evidence."""

from dataclasses import dataclass, replace
from math import sqrt
from statistics import NormalDist


@dataclass(frozen=True)
class Home:
    case: str
    occupied_at_year_end: bool = True
    same_original_approved_e001_configuration: bool = True
    qualifying_access_available_at_year_end: bool = True
    natural_episode_days_in_final_90_days: tuple[int, ...] = (3, 8, 12, 23, 31, 35)
    independently_corroborated_required_adaptation: bool = True
    allowed_residential_access: bool = True
    moved_in_final_90_days: bool = False
    same_asset_or_equivalent_continuous_furnished_service: bool = True
    evidence_available: bool = True
    owned_household_assets: int = 1


def assess(home):
    original_days = {d for d in home.natural_episode_days_in_final_90_days if 0 <= d < 90}
    weeks = {d // 7 for d in original_days}
    eligible = (home.same_original_approved_e001_configuration and home.qualifying_access_available_at_year_end
                and len(original_days) >= 6 and len(weeks) >= 3 and home.independently_corroborated_required_adaptation
                and home.allowed_residential_access and (not home.moved_in_final_90_days or home.same_asset_or_equivalent_continuous_furnished_service))
    included = home.occupied_at_year_end
    return {"case":home.case,"all_occupied_home_denominator":int(included),"original_distinct_days":len(original_days),
            "original_distinct_weeks":len(weeks),"qualified_active_household_count":int(included and eligible and home.evidence_available),
            "indeterminate_within_denominator_if_no_evidence":int(included and not home.evidence_available),
            "owned_eligible_units_are_separate_from_household_count":home.owned_household_assets}


def lower_bound(proportion, effective_n, tests=1):
    """Illustrative Wilson score approximation; real complex surveys need design-based bounds."""
    z = NormalDist().inv_cdf(1 - .05 / tests)
    x = z * z / effective_n
    return (proportion + x / 2 - sqrt(x * (proportion * (1 - proportion) + x / 4))) / (1 + x)


def fixtures():
    control = Home("original_paid_recurrent_use")
    yield assess(control)
    yield assess(replace(control, case="duplicates_same_day_are_one", natural_episode_days_in_final_90_days=(3,3,3,8,12,23)))
    yield assess(replace(control, case="affordable_continuous_furnished_access", owned_household_assets=0))
    yield assess(replace(control, case="third_party_hotel_or_work_use", allowed_residential_access=False, owned_household_assets=0))
    yield assess(replace(control, case="cannot_substitute_an_unqualified_configuration", same_original_approved_e001_configuration=False))
    yield assess(replace(control, case="moved_and_brought_original_asset", moved_in_final_90_days=True))
    yield assess(replace(control, case="moved_and_access_discontinued", moved_in_final_90_days=True,
                         same_asset_or_equivalent_continuous_furnished_service=False))
    yield assess(replace(control, case="unverified_telemetry_opt_out_remains_in_denominator", evidence_available=False))
    yield assess(replace(control, case="household_has_two_paid_qualified_chairs", owned_household_assets=2))
    yield assess(replace(control, case="vacant_home_outside_occupied_frame", occupied_at_year_end=False))


def infer(point, response, design_effect, occupied_sample, tests):
    """Conservatively bound unresolved sampled households while keeping them in the frame."""
    proven_share = point * response
    effective = occupied_sample / design_effect
    return {
        "fraction_responding_with_scorable_data": response, "point_among_observed": point,
        "all_original_occupied_sampled": occupied_sample, "illustrative_design_effect": design_effect,
        "approximate_effective_n": effective, "point_if_all_unresolved_are_adverse": proven_share,
        "point_if_all_unresolved_qualify": proven_share + (1 - response),
        "illustrative_one_sided_95_lower_bound": lower_bound(proven_share, effective, tests),
    }


def survey_examples():
    cases = (
        ("proof_near_the_exact_fifty_percent_boundary", (.501,.65,.69,.72,.76), (1,)*5, 1.35, 3500),
        ("national_majority_but_lowest_quintile_misses", (.40,.46,.55,.64,.70), (1,)*5, 1.4, 4000),
        ("proof_in_all_five_at_seventy_with_documented_margin", (.734,.76,.79,.82,.85), (.997,)*5, 1.35, 5000),
        ("unresolved_observations_fail_to_prove_seventy", (.734,.76,.79,.82,.85), (.94,.96,.97,.98,.98), 1.35, 5000),
        ("very_close_source_mass_point_needs_more_precision", (.700342,.75,.78,.81,.85), (1,)*5, 1.35, 5000),
    )
    for case, points, coverage, deff, n in cases:
        groups = [infer(p,r,deff,n,5) for p,r in zip(points,coverage,strict=True)]
        pooled = sum(g["point_if_all_unresolved_are_adverse"] for g in groups) / 5
        national = lower_bound(pooled, 5 * n / deff, 1)
        worst = min(g["illustrative_one_sided_95_lower_bound"] for g in groups)
        for rank, group in enumerate(groups, 1):
            yield {"case":case,"income_rank_fifth":rank,**group,"minimum_simultaneous_lower_across_fifths":worst,
                   "illustrative_separate_national_95_lower":national,"proves_fifty_in_all_fifths":worst>=.50,
                   "proves_seventy_in_all_fifths":worst>=.70,"proves_fifty_nationally":national>=.50}
