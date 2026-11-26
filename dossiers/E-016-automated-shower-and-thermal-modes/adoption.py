"""E-016 conditional reach, original source replay, and independent resource balances."""
from math import ceil, comb, pi

HOUSEHOLDS = 144_755_301
OWNER_SHARE = .65
# Each tuple is technically and legally eligible stock, activated take-up, and retained repeat use.
REACH = {
    "base": ((.09, .05, .60), (.03, .025, .60)),
    "central": ((.20, .16, .78), (.105, .09, .70)),
    "series_high": ((.82, .94, .89), (.68, .85, .85)),
}
# Water-only and humid-air reach include homes with the combined outcome.
SCOPES = {
    "base": (.015, .004, .012, .004, .22, .035),
    "central": (.083, .033, .049, .019, .50, .080),
    "series_high": (.90, .75, .80, .58, .92, .24),
}
FORECAST_FIELDS = (
    "e245_verified_outlet", "e245_automatic_start_stop", "e245_nontimer",
    "e246_humid", "e246_humid_and_dry", "both_national", "national_fixed_margin_lower",
    "national_fixed_margin_upper", "same_home_automatic_and_humid", "same_home_sensed",
    "same_home_automatic_humid_and_dry", "ordered_deliberate_path", "automatic_share_of_ordered"
)
# Published percentage-point outputs transcribed from the approved AST00 scenario replay.
FORECAST = {
    "cautious": (93.068991,19.865800,5.036766,63.541597,5.183967,13.637032,0,19.865800,5.318443,1.728763,0.435082,33.187198,13.812113),
    "central": (97.626225,45.767604,20.864596,89.616877,15.282571,42.583693,35.384481,45.767604,27.679400,13.395046,4.864770,48.311232,36.424753),
    "wide": (99.573375,75.118136,50.581192,97.249148,34.238699,74.126270,72.367284,75.118136,64.489855,43.424582,22.913598,30.138550,68.150631),
}


def approved_forecast():
    for case, values in FORECAST.items():
        yield {"case": case, **dict(zip(FORECAST_FIELDS, (f"{v/100:.8f}" for v in values), strict=True))}


def households():
    owner_count = round(HOUSEHOLDS * OWNER_SHARE)
    renter_count = HOUSEHOLDS - owner_count
    homes, inputs = [], []
    for case, rates in REACH.items():
        kept = 0
        for tenure, count, rate in zip(("owner", "renter"), (owner_count, renter_count), rates, strict=True):
            compatible, takeup, retained = rate
            active = round(count * compatible * takeup * retained)
            kept += active
            inputs.append({
                "case": case, "tenure": tenure, "occupied_homes": count,
                "legal_and_physical_eligibility": compatible, "paid_or_sponsored_activation_given_eligible": takeup,
                "routine_use_given_activation": retained, "active_full_qualified_homes": active
            })
        water_owner, water_rent, steam_owner, steam_rent, sensed, dry = SCOPES[case]
        water = round(owner_count * water_owner + renter_count * water_rent)
        steam = round(owner_count * steam_owner + renter_count * steam_rent)
        assert kept <= min(water, steam)
        homes.append({
            "case": case, "occupied_households": HOUSEHOLDS, "automated_water_homes": water,
            "same_shower_humid_homes_with_or_without_automatic_water": steam,
            "combined_ordinary_automatic_and_humid": kept, "combined_household_share": kept / HOUSEHOLDS,
            "same_shower_with_actual_readiness_and_departure": round(kept*sensed),
            "same_shower_with_automatic_water_and_separate_humid_and_dry_modes": round(kept*dry)
        })
    return homes, inputs


def high_installation_rate(target, year, previous, retention, fit_channels):
    prior_surviving = previous * retention**2
    # Constant flow of commissioned first/renewed homes in each modeled two-year step.
    first_homes = ceil(max(0, target - prior_surviving) / (1+retention))
    additional_units = ceil(.075 * first_homes)
    installations = first_homes + additional_units
    exhausted_new = min(745_000, first_homes) if year >= 2032 else min(298_000, first_homes)
    major_existing = min(round(.18 * installations), 860_000, installations - exhausted_new)
    clean_retrofit = installations - exhausted_new - major_existing
    fit_cap = round(fit_channels * 3_734_000)
    hours = exhausted_new*7 + major_existing*27 + clean_retrofit*8.5
    return {
        "year": year, "annual_working_scope_retention": retention,
        "active_target": target, "annual_first_or_requalified_homes": first_homes,
        "annual_additional_installations_in_same_homes": additional_units,
        "annual_commissioned_units": installations, "factory_starts_at_96_5pct_yield_if_all_new": ceil(installations/.965),
        "new_build_channel_units": exhausted_new, "major_rework_channel_units": major_existing,
        "drop_in_or_low_disturbance_existing_units": clean_retrofit,
        "existing_project_channel_if_fraction_of_2023_volume": fit_cap,
        "low_disturbance_units_outside_modeled_existing_project_channel": max(0,clean_retrofit-fit_cap),
        "professional_trade_and_verification_hours": round(hours),
        "worker_equivalents_at_1530_productive_hours": ceil(hours/1530)
    }


def high_installation_ramp(homes):
    target = next(row["combined_ordinary_automatic_and_humid"] for row in homes if row["case"] == "series_high")
    checkpoints = ((2030, .025), (2032, .145), (2034, .45), (2036, 1))
    for retention in (.88, .94, .97):
        previous = 0
        for year, fraction in checkpoints:
            need = round(target*fraction)
            yield high_installation_rate(need, year, previous, retention, .50)
            previous = need


def engineering_sensitivities(homes):
    high = next(row["combined_ordinary_automatic_and_humid"] for row in homes if row["case"] == "series_high")
    flow_lpm = 2*3.785411784
    watts = flow_lpm/60*4186*20/1000
    purge_liters = pi*(.0127/2)**2*15*1000
    for label, duty, energy_per_event, power_budget, profiles in (
        ("light", 52, 1.25, 6, 2),
        ("reference", 104, 1.9, 6, 2),
        ("frequent", 208, 3.2, 9, 2)
    ):
        annual = duty*energy_per_event
        yield {
            "use_case": label, "humid_sessions_per_active_home_year": duty, "metered_energy_assumption_kwh_per_session": energy_per_event,
            "steam_and_recovery_annual_kwh_home": round(annual,2),
            "steam_and_recovery_annual_home_cost_at_0_18_dollars_kwh": round(annual*.18,2),
            "series_high_incremental_load_twh": round(annual*high/1e9,3),
            "generator_nameplate_kw": power_budget, "illustrative_water_delivered_kw_at_20k_and_2_gpm": round(watts,3),
            "potential_unmanaged_coincident_input_kw_at_one_to_one_water_heating": round(watts+power_budget,3),
            "approx_purge_liters": round(purge_liters, 3), "ideal_purge_seconds": round(purge_liters/flow_lpm*60,2),
            "liters_each_extra_10_seconds_flow": round(flow_lpm/6,3), "original_qualified_resident_profiles": profiles
        }


def p_at_least(successes, n, p):
    return sum(comb(n, k)*p**k*(1-p)**(n-k) for k in range(successes,n+1))


def cadence_sensitivity():
    for label, water, humid, handover in (
        ("closely monitored beta", .94, .93, .96), ("initial paid service", .91, .91, .91),
        ("reliable units and local service", .98, .97, .99), ("poor shared plumbing condition", .85, .89, .88)
    ):
        p_water = p_at_least(18, 20, water)
        p_humid = p_at_least(9, 10, humid)
        intersection_independent = p_water*p_humid
        yield {
            "case": label, "per_water_episode_assumption": water, "per_humid_request_assumption": humid,
            "one_home_18_of_20_probability": round(p_water,6), "one_home_9_of_10_probability": round(p_humid,6),
            "both_home_counts_if_independent": round(intersection_independent,6),
            "both_home_counts_fixed_margin_lower": round(max(0,p_water+p_humid-1),6),
            "both_home_counts_fixed_margin_upper": round(min(p_water,p_humid),6),
            "per_handover_assumption": handover,
            "one_offer_90pct_of_96_original_physical_transitions": round(p_at_least(87,96,handover),6),
            "illustrative_two_offers_10_of_12_homes_each": round(p_at_least(10,12,intersection_independent)**2,6)
        }


def trial_budget():
    for activity, n, unit in (
        ("independent manufacturers and envelope prototypes", 2, 1_140_000),
        ("bench water, environmental and fault pairs", 140, 11_500),
        ("original paired paid homes, instrument and follow-up", 30, 53_500),
        ("independent dry comparator and long moisture recovery", 16, 60_900),
        ("installation and off-grid conformance qualification", 6, 307_000),
        ("measurement assurance and independent evidence archive", 1, 760_000),
    ):
        yield {"work": activity, "units": n, "cost_per_unit_real_2026": unit, "cost_real_2026": n*unit}
