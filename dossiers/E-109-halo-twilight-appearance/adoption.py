"""E-109 approved probability replay, service uptake, and observatory economics."""
from math import atan, ceil, degrees, log10, radians, sin, sqrt

FORECAST_FIELDS = (
    "main_bright_seasonal_scene", "main_low_glint", "main_flash_rich", "same_geometry_dim_or_fewer",
    "other_or_optically_unverified_fleet", "no_qualifying_fleet", "active_fleet",
    "eight_planes", "bright_scene_given_eight_planes", "bright_share_of_main_and_dim", "early_e037", "otherwise"
)
# Printed percentages from the approved orbital/photometric outcome replay.
FORECAST = {
    "slow": (.097,.054,.024,2.635,6.046,91.223,8.78,3.20,3.03,3.55,.41,.07),
    "central": (.725,.409,.178,7.797,11.573,79.904,20.10,9.83,7.38,8.51,2.16,.44),
    "rapid": (3.290,1.890,.803,16.425,15.966,64.319,35.68,22.38,14.70,16.69,6.47,1.66)
}


def forecasts():
    for case, fields in FORECAST.items():
        yield {"case":case, **dict(zip(FORECAST_FIELDS,(f"{x/100:.5f}" for x in fields),strict=True))}


def wider_reach():
    # Geography-aware annual service reach is an assumption for any eligible orbital catalog.
    for case, address, awareness, retained, sites, corridor, venue_nights, seats, take, monitoring, app_paid in (
        ("base", 18_000_000,.038,.19,45,12,18,52,.57,38,.027),
        ("central",39_000_000,.11,.28,185,34,28,65,.64,92,.041),
        ("series_high",72_000_000,.32,.45,820,140,40,91,.72,360,.075)
    ):
        recurring = round(address*awareness*retained)
        true_scene = round(18_000_000*.44*.68*.44) if case=="series_high" else 0
        yield {
            "case":case, "us_addressable_people_across_all_eligible_locations":address, "awareness":awareness,
            "retained_given_awareness":retained, "annual_recurring_us_view_service_people":recurring,
            "paying_probability_among_recurring":app_paid, "paid_forecast_membership_people_all_providers":round(recurring*app_paid),
            "public_hosting_venues":sites, "venues_in_approx_32n_validation_corridor":corridor,
            "annual_qualified_program_nights_each_site_across_all_viewable_objects":venue_nights,
            "accessible_seat_capacity_each_night":seats, "occupied_ticket_or_free_seat_fraction":take,
            "annual_hosted_attendances_potentially_repeat":round(sites*venue_nights*seats*take),
            "us_independent_technical_monitoring_customers":monitoring,
            "projected_distinct_unaided_witnesses_of_original_scene_given_series_high":true_scene
        }


def high_backcast(reach):
    high=reach[-1]
    for year, fraction, trained_new_site_hours in (
        (2030,.045,96),(2032,.18,88),(2034,.50,71),(2036,1,64)
    ):
        sites=round(high["public_hosting_venues"]*fraction)
        campus=round(high["venues_in_approx_32n_validation_corridor"]*fraction)
        science=round(high["us_independent_technical_monitoring_customers"]*fraction)
        yield {
            "year":year,"all_object_recurring_us_viewers":round(high["annual_recurring_us_view_service_people"]*fraction),
            "host_venues":sites,"corridor_venues":campus,"technical_customers":science,
            "annual_qualified_original_seat_attendances":round(high["annual_hosted_attendances_potentially_repeat"]*fraction),
            "annual_possible_staff_hours_at_20pct_renovation_and_12pct_replacement":ceil(sites*.32*trained_new_site_hours),
            "canonical_external_scene_credit_available":year==2036
        }


def orbital_sizing():
    mean_radius, altitude, mu, n = 6371,800,398600.4418,1375
    shell=mean_radius+altitude
    speed=sqrt(mu/shell)
    from math import pi
    spacing=2*pi*shell/n
    for elevation in (10,20,45,50,90):
        s=sin(radians(elevation))
        distance=sqrt((mean_radius*s)**2+shell**2-mean_radius**2)-mean_radius*s
        airmass=1/s
        attenuation=5*log10(distance/altitude)+.2*(airmass-1)
        yield {
            "elevation_deg":elevation, "slant_km":round(distance,3), "circular_speed_km_s":round(speed,5),
            "mean_slot_distance_km":round(spacing,4), "slot_period_seconds":round(spacing/speed,5),
            "upper_transverse_projected_spacing_deg":round(2*degrees(atan(spacing/(2*distance))),4),
            "angular_rate_upper_deg_s_without_ground_rotation":round(degrees(speed/distance),4),
            "magnitude_range_and_illustrative_extinction_penalty":round(attenuation,4),
            "visual_m_if_zenith_reference_1":round(1+attenuation,4),
            "visual_m_if_zenith_reference_4":round(4+attenuation,4),
            "visual_m_if_zenith_reference_6_5":round(6.5+attenuation,4),
            "iau_reference_normalized_to_800_km":round(7+2.5*log10(800/550),4)
        }


def monitoring_budget():
    for case, target, assign, acceptable, installation, annual, core, replacement in (
        ("base",18,88,.49,64000,39500,1250000,.11),
        ("central",56,115,.62,57000,35000,1990000,.08),
        ("series_high",150,134,.68,47500,27400,3500000,.075)
    ):
        prior=cumulative=discounted=0
        for year, scale in enumerate((.07,.13,.22,.34,.50,.67,.82,.92,1,1.10),2028):
            active=round(target*scale)
            installs=active-prior+round(prior*replacement)
            quality=round(active*assign*acceptable)
            field_cost=active*annual
            core_cost=round(core*(.32+.68*scale))
            spend=installs*installation+field_cost+core_cost
            cumulative+=spend
            discounted+=spend/(1.12**(year-2027))
            yield {
                "case":case,"year":year,"eligible_active_public_instrument_sites":active,
                "new_or_replacement_instruments":installs,"original_assigned_site_windows":active*assign,
                "independently_usable_calibrated_site_windows":quality,"capex_commissioning":installs*installation,
                "field_cash":field_cost,"open_core_and_audit_cash":core_cost,"gross_public_cash":spend,
                "spent_each_calibrated_site_window":round(spend/quality,2),"cumulative_gross_contract_cash":cumulative,
                "cumulative_npv_as_of_2027":round(discounted)
            }
            prior=active


def validation():
    for name,count,cost in (
        ("original reference paired sky and horizon stations",3,187000),
        ("planned independent field night opportunities",72,11200),
        ("independent visual and comparison-star audit samples",330,1380),
        ("archival and clock-data releases",2,176000),
        ("independent source and availability documentation",1,195000),
        ("post-campaign reconstruction and external review",1,398000)
    ):
        yield {"work":name,"original_planning_units":count,"real_cost_per_unit_2026":cost,"real_cash_cost":count*cost}
