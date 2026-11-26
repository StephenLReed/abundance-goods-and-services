"""Approved forecast, U.S. uptake and physical limits for E-017."""
from math import ceil
from statistics import NormalDist

HOUSEHOLDS = 144_755_301
SUPPORT_HOUSEHOLD_SHARE = .09
FIELDS = (
    "parent_routine_teeth_and_gumline", "parent_both_arches_one_insertion", "parent_additional_soft_regions",
    "same_device_concurrent", "under_one_minute", "expanded_fitting", "ordered_multistep",
    "same_cycle_without_concurrency_proven", "concurrent_share_of_ordered_pair",
    "conditional_early_e037", "conditional_no_early_e037"
)
# Percentage points as published in the approved SWM00 replay.
FORECAST = {
    "restricted": (24.176718, 8.538738, 1.571572, .407425, .132114, .161022, 65.983382, 1.164147, .613676, .763683, .376740),
    "central": (46.032162, 23.148371, 7.283668, 3.564156, 1.974915, 1.918826, 73.974271, 3.719512, 4.596632, 6.243090, 3.034786),
    "rapid": (72.258533, 50.948862, 25.783760, 17.986990, 13.633488, 14.069632, 71.769651, 7.796770, 20.039731, 27.362225, 13.163777),
}
# Technical and logistical fit, paid or sponsored activation, routine repeat use.
RATES = {
    "base": ((.085, .011, .60), (.068, .040, .67)),
    "central": ((.27, .043, .72), (.21, .092, .74)),
    "series_high": ((.82, .91, .89), (.76, .83, .86)),
}
# Related cumulative scope shares, and other strong branches as shares of concurrent.
BRANCHES = {
    "base": (.014, .0052, .00165, .23, .09, 1.09),
    "central": (.083, .042, .020, .51, .30, 1.20),
    "series_high": (.87, .77, .72, .73, .71, 1.48),
}


def approved_forecast():
    for case, values in FORECAST.items():
        yield {"case": case, **dict(zip(FIELDS, (f"{v/100:.8f}" for v in values), strict=True))}


def households():
    support = round(HOUSEHOLDS*SUPPORT_HOUSEHOLD_SHARE)
    counts = HOUSEHOLDS-support, support
    totals, detail = [], []
    for case, rates in RATES.items():
        active = 0
        for label, count, (fit, activate, continue_use) in zip(
            ("general_home", "regular_dedicated_support_home"), counts, rates, strict=True
        ):
            qualified = round(count*fit*activate*continue_use)
            active += qualified
            detail.append({
                "case": case, "home_type": label, "addressed_homes": count, "clinically_validated_fit_and_access": fit,
                "paid_or_sponsored_activation_given_fit": activate,
                "recurrent_use_given_activation": continue_use, "qualifying_concurrent_homes": qualified
            })
        routine, one, soft, shorter, fit_extension, heads = BRANCHES[case]
        totals.append({
            "case": case, "occupied_us_households": HOUSEHOLDS,
            "automated_teeth_and_gumline_homes": round(routine*HOUSEHOLDS),
            "same_insertion_both_arches_homes": round(one*HOUSEHOLDS),
            "same_cycle_verified_soft_and_hard_homes": round(soft*HOUSEHOLDS),
            "concurrent_full_homes": active, "concurrent_share_households": active/HOUSEHOLDS,
            "concurrent_under_60_seconds_homes": round(active*shorter),
            "homes_using_designs_with_expanded_fit_evidence": round(active*fit_extension),
            "active_concurrent_personal_fits": round(active*heads)
        })
    return totals, detail


def backcast(homes):
    high = homes[-1]["concurrent_full_homes"]
    people_per_home = BRANCHES["series_high"][-1]
    for retention in (.87, .93, .97):
        last = 0
        for year, cumulative in ((2030,.019),(2032,.12),(2034,.43),(2036,1)):
            objective = round(high*cumulative)
            commissions = ceil(max(0,objective-last*retention**2)/(1+retention))
            handles = ceil(commissions*1.17)
            new_fits = ceil(commissions*people_per_home)
            annual_dedicated_refills = ceil(objective*people_per_home*2.55)
            reviews = ceil(new_fits*.31+objective*people_per_home*.14)
            minutes = reviews*16
            yield {
                "year": year, "retained_scope_annual": retention, "active_concurrent_target": objective,
                "annual_first_or_requalified_homes": commissions, "annual_new_or_replacement_handles": handles,
                "new_dedicated_fits_in_active_homes_a_year": new_fits,
                "annual_dedicated_replacement_heads": annual_dedicated_refills,
                "annual_gross_handle_starts_at_97pct_yield_if_all_new": ceil(handles/.97),
                "annual_gross_head_starts_at_96pct_yield_if_all_new": ceil((new_fits+annual_dedicated_refills)/.96),
                "annual_professional_fit_check_and_review_events": reviews, "licensed_review_minutes": minutes,
                "review_equivalents_at_1450_productive_hours": ceil(minutes/60/1450)
            }
            last=objective


def study_size():
    power = NormalDist().inv_cdf(.8)
    for name, margin, sd, alpha, design_effect, retention in (
        ("one_point_original_single_outcome", 1, 3, .025, 1, 1),
        ("five_soft_regions_with_simultaneous_intervals", 1, 3, .005, 1, 1),
        ("five_regions_plus_fit_and_missingness", 1, 3, .005, 1.18, .81),
        ("parent_whole_mouth_effect_only", 10, 20, .025, 1, 1)
    ):
        p = ceil(((NormalDist().inv_cdf(1-alpha)+power)*sd/margin)**2)
        yield {
            "case": name, "noninferiority_margin_own_units": margin, "paired_difference_sd": sd, "one_tail_alpha": alpha,
            "completed_independent_equivalent_pairs": p, "design_effect": design_effect,
            "complete_fraction": retention, "original_assigned_pairs_planning": ceil(p*design_effect/retention)
        }


def use_burden():
    for name, device_cycle, device_cleanup, routine_clock, routine_cleanup in (
        ("short_cleaning_and_lower_cleanup", 55, 20, 240, 18),
        ("reference_matched_effect", 90, 40, 240, 18),
        ("high_cleanup_and_little_time_advantage", 160, 100, 240, 18)
    ):
        yield {
            "case": name, "device_seconds_through_withdrawal": device_cycle, "device_cleanup_seconds": device_cleanup,
            "comparator_seconds_through_withdrawal": routine_clock, "comparator_cleanup_seconds": routine_cleanup,
            "annual_user_hours_saved_at_two_cycles_day": round((routine_clock+routine_cleanup-device_cycle-device_cleanup)*730/3600,3)
        }


def validation_budget():
    for item, count, price in (
        ("independent OEM product platforms", 2, 1720000),
        ("equivalence and calibrated timing lab work", 154, 11800),
        ("original clinical participants across comparator protocols", 400, 14800),
        ("households and independent timed observation windows", 24, 34600),
        ("additional fit cohort and accessible delivery", 64, 18700),
        ("independent adverse and payment follow-up", 1, 940000)
    ):
        yield {"activity": item, "units": count, "cash_cost_per_unit_real_2026": price, "cost_real_2026": count*price}


def access_program():
    """Illustrative payer program for qualified participants, including fallback and evaluation."""
    for case, active_2036, retention, kit_cost, annual, extra_share, extra_hours in (
        ("base", 25_000, .79, 365, 265, .25, 10),
        ("central", 145_000, .85, 320, 206, .15, 8),
        ("series_high", 600_000, .89, 255, 162, .12, 7),
    ):
        previous = cumulative = npv = 0
        for year, scale in enumerate((.007, .025, .062, .12, .22, .38, .55, .76, 1, 1.14), 2028):
            active = round(active_2036*scale)
            new = active - round(previous*retention)
            fallback_people = round(active*extra_share)
            component = new*kit_cost
            annual_service = active*annual
            fallback = fallback_people*extra_hours*29
            independent = active*28 + min(5_000_000, 2_000_000*scale)
            gross = component+annual_service+fallback+independent
            cumulative += gross
            npv += gross/(1.12**(year-2027))
            yield {
                "case": case, "year": year, "qualified_active_persons": active, "new_or_requalified_persons": new,
                "access_kit_and_activation_cash": component, "continuing_service_and_refills_cash": annual_service,
                "additional_authorized_fallback_hours": fallback_people*extra_hours, "separately_funded_fallback_cash": fallback,
                "independent_verification_cash": round(independent), "gross_cash_real_2026": round(gross),
                "budget_per_active_person": round(gross/active,2), "cumulative_cash_real_2026": round(cumulative),
                "cumulative_npv_2027": round(npv)
            }
            previous = active
