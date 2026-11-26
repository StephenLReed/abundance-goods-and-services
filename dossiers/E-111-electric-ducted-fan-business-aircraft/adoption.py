"""E-111 approved roadmap probabilities and deployment backcast."""
from math import ceil

FORECAST_KEYS = (
    "representative", "qualified_type_design", "recurrent_electric_before_sound",
    "quiet_500_nmi", "quiet_1000_nmi", "quiet_1500_nmi",
    "generator", "fuel_cell", "battery", "without_combustion", "same_e110_airframes",
    "conventional_ordered", "remaining_ordered", "quiet_electric_share_of_ordered_pair",
    "early_e037", "other_e037_timing", "maximal_mode_overlap_lower", "no_mode_overlap_upper",
)
# Exact printed percent points from the approved scenario script.
FORECAST = {
    "slow": (25.53,4.05,1.16,.765,.386,.137,.444,.246,.081,.326,.030,83.50,15.74,.91,3.90,.50,.44,.77),
    "central": (40.30,11.47,4.96,3.902,2.086,.790,2.286,1.281,.444,1.710,.278,81.60,14.49,4.56,12.81,2.14,2.29,4.01),
    "rapid": (58.40,26.33,15.39,13.360,7.620,3.082,8.122,4.600,1.680,6.132,1.456,74.55,12.09,15.20,27.36,6.16,8.12,14.40),
}


def forecast():
    for case, values in FORECAST.items():
        yield {"case":case, **dict(zip(FORECAST_KEYS,(f"{x/100:.5f}" for x in values),strict=True))}


def demand():
    for case, eligible, conventional, turbine, fuel_cell, battery, long, farther, joint, hubs in (
        ("base",5500,220,0,0,0,0,0,0,0),
        ("central",6500,810,0,0,0,0,0,0,0),
        ("conditional_central_if_authorized_early",6500,810,8,4,0,4,0,0,6),
        ("series_high",7800,1900,190,65,5,145,53,88,47),
    ):
        full=turbine+fuel_cell+battery
        trips=round(full*410*.78/1.95)
        assert farther<=long<=full and joint<=full
        yield {
            "case":case,"potentially_addressable_us_large_aircraft":eligible,"verified_quiet_conventional":conventional,
            "strict_quiet_electric_turbogenerator":turbine,"strict_quiet_electric_fuel_cell":fuel_cell,
            "strict_quiet_battery":battery,"distinct_strict_quiet_electric_at_500nm":full,
            "strict_1000nm_subset":long,"strict_1500nm_subset":farther,"exact_same_e110_tails_and_missions":joint,
            "qualified_normal_airports":hubs,"annual_recurrent_operating_hours":full*410,
            "annual_ordinary_qualified_legs":trips,"annual_estimated_boardings_at_6_4":round(trips*6.4)
        }


def fleet_backcast():
    previous=joint_previous=0
    for year,fleet,combination,airport,cryo,battery in (
        (2032,7,2,4,2,0),(2033,29,7,9,4,0),(2034,76,19,17,7,3),(2035,151,46,30,11,6),(2036,260,88,47,18,10)
    ):
        new=fleet-round(previous*.965)
        joint_new=combination-round(joint_previous*.97)
        yield {
            "year":year,"high_active_qualified_quiet_electric_tails":fleet,"annual_replacements_or_first_service_tails":new,
            "gross_airframe_starts_at_94pct_yield":ceil(new/.94),"same_e110_active_qualifying_tails":combination,
            "same_e110_first_or_requalified_tails_year":joint_new, "qualified_airports_any_source":airport,
            "hydrogen_qualified_airports_including_overlap":cryo,"battery_qualified_airports_including_overlap":battery
        }
        previous,joint_previous=fleet,combination


def funded_airports():
    """Illustrative separately governed purchasing of qualified airport interfaces."""
    shapes = (.04,.09,.16,.26,.40,.55,.70,.84,1,1.12)
    for case, electric, cryo, ch_build, h_build, ch_run, h_run, staff_factor in (
        ("base",4,2,8.1e6,15.8e6,640000,1280000,1.15),
        ("central",11,5,7.7e6,14.5e6,590000,1090000,1),
        ("series_high",18,26,6.3e6,12.1e6,490000,920000,.85)
    ):
        prior_e=prior_h=cash_to_date=present_value=0
        for year, proportion in enumerate(shapes,2028):
            charge_sites, cryo_sites=round(electric*proportion),round(cryo*proportion)
            charge_projects=charge_sites-prior_e+round(prior_e*.065)
            cryo_projects=cryo_sites-prior_h+round(prior_h*.05)
            cap=charge_projects*ch_build+cryo_projects*h_build
            running=charge_sites*ch_run+cryo_sites*h_run
            fixed=staff_factor*(480000+(charge_sites+cryo_sites)*52000)
            gross=cap+running+fixed
            cash_to_date+=gross
            present_value+=gross/(1.13**(year-2027))
            yield {
                "case":case,"year":year,"active_electric_service_interfaces":charge_sites,"active_liquid_hydrogen_interfaces":cryo_sites,
                "charge_installation_and_replacement_projects":charge_projects,"cryo_installation_and_replacement_projects":cryo_projects,
                "new_and_replacement_capital":round(cap),"operational_capacity_and_maintenance_cash":round(running),
                "independent_quality_and_monitoring":round(fixed),"total_program_cash_2026_dollars":round(gross),
                "cumulative_cash":round(cash_to_date),"cumulative_2027_npv":round(present_value)
            }
            prior_e,prior_h=charge_sites,cryo_sites


def program_budget():
    for stage, generator, fuel_cell, battery in (
        ("baseline airframe and independent energy sizing",560,720,610),
        ("ground integration, containment, thermal and uncertainty",325,675,680),
        ("test aircraft and conformity evidence",615,760,630),
        ("certification studies, acoustics and operational authorization",520,690,530),
        ("tooling and stage-one airport partnerships",395,570,390),
        ("reserve through first operations",395,525,310)
    ):
        yield {
            "first_entry_work":stage,"series_turbine_real_2026_million":generator,
            "fuel_cell_real_2026_million":fuel_cell,"battery_real_2026_million":battery
        }
