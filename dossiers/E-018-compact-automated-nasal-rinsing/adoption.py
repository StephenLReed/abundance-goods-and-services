"""Approved forecast, recurring household reach and high-case physical backcast."""
from math import ceil, sqrt
from statistics import NormalDist

HOMES = 144_755_301
FREQUENT_SHARE = .28
FORECAST_FIELDS = (
    "two_legal_compact_offers", "two_original_recurring_paid_offers", "measured_automatic_stop",
    "qualified_adaptation_after_endpoint_proof", "supervised_hands_free", "active_one_percent",
    "ordered_manual_alternative", "compact_share_of_ordered_pair"
)
# Percentage points from the approved CNR00 replay.
FORECAST = {
    "restricted": (89.800000, 72.864000, 35.270400, 19.921704, 13.411200, 17.798880, 24.138880, 75.115296),
    "central": (97.200000, 91.533600, 67.991760, 52.167354, 36.217296, 40.205160, 7.818856, 92.130183),
    "fast_adoption": (99.420000, 97.961960, 87.992022, 79.287964, 62.013452, 68.263190, 1.961700, 98.036802)
}
# Fit and eligible access, purchase among those eligible, continued qualifying use.
RATES = {
    "base": ((.38,.14,.40),(.11,.035,.23)),
    "central": ((.59,.27,.52),(.25,.081,.38)),
    "series_high": ((.93,.91,.88),(.67,.75,.59))
}
# Fractions of the basic compact scope, with adaptation nested inside auto stop.
EXTENSIONS = {
    "base": (.17,.05,.011,.09),
    "central": (.37,.21,.047,.165),
    "series_high": (.82,.67,.24,.22)
}


def approved_forecast():
    for case, values in FORECAST.items():
        yield {"case": case, **dict(zip(FORECAST_FIELDS, (f"{v/100:.8f}" for v in values), strict=True))}


def households():
    recurring = round(HOMES*FREQUENT_SHARE)
    totals, detail = [], []
    for case, rates in RATES.items():
        active = 0
        for segment, count, (eligible, takeup, stick) in zip(
            ("frequent_suitable_use_opportunities", "seasonal_occasional_or_other"),
            (recurring, HOMES-recurring), rates, strict=True
        ):
            retained = round(count*eligible*takeup*stick)
            active += retained
            detail.append({
                "case":case, "segment":segment, "occupied_homes":count,
                "technical_and_indicated_fit":eligible, "activation_given_eligible":takeup,
                "actual_qualified_use_given_activation":stick, "active_independently_qualified_homes":retained
            })
        stop, adaptive, hands, manual = EXTENSIONS[case]
        totals.append({
            "case":case, "occupied_households":HOMES, "active_qualified_compact_homes":active,
            "compact_share_of_occupied_homes":active/HOMES, "same_with_verified_automatic_end":round(active*stop),
            "same_with_verified_end_and_adaptation":round(active*adaptive),
            "same_with_supervised_hands_free_qualification":round(active*hands),
            "separately_active_manual_homes_including_overlap":round(HOMES*manual)
        })
    return totals, detail


def high_supply_ramp(homes):
    target = homes[-1]["active_qualified_compact_homes"]
    for retention in (.84,.91,.96):
        prior = 0
        for year, fraction in ((2030,.044),(2032,.19),(2034,.49),(2036,1)):
            stock = round(target*fraction)
            new_homes = ceil((stock-prior*retention**2)/(1+retention))
            appliances = ceil(new_homes*1.12)
            people = round(stock*1.15)
            compatible_use_events = people*68
            packs = ceil(compatible_use_events*.70/30)
            annual_review_events = ceil(new_homes*.13+stock*.035)
            yield {
                "year":year, "annual_scope_retention":retention, "active_compact_target":stock,
                "annual_new_or_requalified_homes":new_homes, "annual_qualified_unit_placements":appliances,
                "annual_factory_starts_at_97pct_yield":ceil(appliances/.97),
                "active_personal_interfaces":people, "annual_modeled_appropriate_sessions":compatible_use_events,
                "annual_box_equivalents_30_compatible_single_use_packs_70pct":packs,
                "annual_review_or_qualified_phone_support_sessions":annual_review_events,
                "support_staff_equivalents_at_12_minutes_and_1460_hours":ceil(annual_review_events*.2/1460)
            }
            prior = stock


def weighted_use_examples():
    for name, strata, inflation in (
        ("reported_above_one_percent_but_lower_bound_below", ((1600,21,1.1),(800,11,.8)), 1.6),
        ("adequate_measured_headroom", ((1600,33,1.1),(800,21,.8)), 1.6),
        ("installed_devices_with_inadequate_original_use", ((1600,13,1.1),(800,8,.8)), 1.6)
    ):
        weight = sum(n*w for n, _, w in strata)
        effect_n = (weight**2 / sum(n*w*w for n, _, w in strata))/inflation
        point = sum(m*w for _, m, w in strata)/weight
        z = NormalDist().inv_cdf(.95)
        denominator = 1+z*z/effect_n
        error = z*sqrt(point*(1-point)/effect_n+z*z/(4*effect_n**2))
        lower = max(0,(point+z*z/(2*effect_n)-error)/denominator)
        yield {
            "case":name, "original_households":sum(n for n,_,_ in strata),
            "observed_used_six_times_across_three_weeks":sum(m for _,m,_ in strata),
            "point_share":point, "assumed_residual_cluster_and_design_effect":inflation,
            "weighted_effective_n":round(effect_n,1), "synthetic_wilson_one_sided_lower":lower,
            "meets_one_percent_active": lower>=.01
        }


def resource_sensitivity():
    for label, seconds, capture, setup, bath in (
        ("lower_overhead_bench_example",45,.97,30,70),
        ("reference_bench_example",60,.95,60,70),
        ("higher_overhead_bench_example",60,.90,120,70)
    ):
        yield {
            "case":label, "nonhuman_bench_inlet_ml":230, "bench_capture_share":capture,
            "bench_ml_returned":round(230*capture,2), "bench_ml_unassigned_before_independent_reconciliation":round(230*(1-capture),2),
            "illustrative_metered_cycle_seconds":seconds, "setup_and_cleanup_seconds":setup,
            "total_elapsed_seconds":seconds+setup, "conventional_workflow_sensitivity_seconds":bath,
            "annual_hours_delta_at_68_appropriate_events":round((seconds+setup-bath)*68/3600,3)
        }


def validation_budget():
    for label,count,unit in (
        ("independent compact platforms and metrology",2,870000),
        ("original geometry and active comparator lab units",30,38000),
        ("initially assigned clinical participants",120,17700),
        ("original paid observation homes",32,27200),
        ("controlled endpoint and supervised fit bench",130,8900),
        ("weighted population and support study",2400,520),
        ("independent safety and quality adjudication",1,745000)
    ):
        yield {"work":label, "count":count, "cost_per_unit_real_2026":unit, "total_real_2026":count*unit}


def access_program():
    for case, target, retention, activation, recurring, supervised_share in (
        ("base",12000,.80,195,162,.20),
        ("central",80000,.85,158,130,.17),
        ("series_high",360000,.90,133,101,.15)
    ):
        prior = cumulative = npv = 0
        for year, scale in enumerate((.008,.028,.065,.14,.23,.39,.57,.78,1,1.13), 2028):
            active = round(target*scale)
            new = active-round(prior*retention)
            supervised = round(active*supervised_share)
            activation_cost = new*activation
            supply_and_service = active*recurring
            additional_support = supervised*4*49
            verification = active*27+round(560000*scale)
            gross = activation_cost+supply_and_service+additional_support+verification
            cumulative += gross
            npv += gross/1.12**(year-2027)
            yield {
                "case":case, "year":year, "active_eligible_participants":active, "new_or_resumed_participants":new,
                "distinct_assisted_participants":supervised, "new_kit_and_fit_cash":activation_cost,
                "annual_appropriate_supply_and_service_cash":supply_and_service,
                "authorized_staff_hours_separately_budgeted":supervised*4, "incremental_staff_cash":additional_support,
                "independent_verification_cash":verification, "gross_cash_real_2026":gross,
                "gross_per_active_participant":round(gross/active,2), "program_cumulative_cash":cumulative,
                "program_cumulative_npv_2027":round(npv)
            }
            prior=active
