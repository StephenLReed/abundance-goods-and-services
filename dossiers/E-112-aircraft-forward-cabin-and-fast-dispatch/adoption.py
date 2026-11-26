"""Approved E-112 forecast, uptake by actual scope and common-aircraft scaling."""
from math import ceil

KEYS=(
    "platform_and_cabin_fit","approved_cabin","original_recurrent_cabin_berth","independent_fast_private_service",
    "same_cabin_and_20min","same_cabin_and_10min","contiguous_joint","ordered_forward_display",
    "ordered_plain_window_service","literal_share_of_qualified_ordered_routes"
)
PCT={
    "slow":(13,4.68,2.39,79,1.313,.197,.368,20.98,56.71,1.66),
    "central":(27,13.50,9.18,90,6.885,1.859,2.616,41.56,41.56,7.65),
    "rapid":(50,31.50,24.89,96,21.899,9.854,12.044,51.87,22.23,22.81),
}


def forecast():
    for case,vals in PCT.items():
        yield {"case":case,**dict(zip(KEYS,(f"{v/100:.5f}" for v in vals),strict=True))}


def reach():
    for case,elig,berths,early,cabin,both,one_panel,extreme,triple,airports,per_site,win in (
        ("base",4700,380,90,0,0,0,0,0,40,1120,.72),
        ("central",6100,1150,315,0,0,0,0,0,155,1730,.81),
        ("central_conditional_on_early_certification",6100,1150,315,28,16,0,0,0,155,1730,.81),
        ("series_high",7500,2900,1500,180,133,44,48,76,565,2450,.88)
    ):
        yield {
            "case":case,"estimated_addressable_us_cabin_aircraft":elig,"operating_approved_berth_any_view":berths,
            "with_passenger_forward_video_and_berth":early,"recurrent_original_forward_glazing_and_berth":cabin,
            "joint_same_cabin_and_20_minute_program":both,"continuous_panel_joint_subset":one_panel,
            "ten_minute_joint_subset":extreme,"cabin_tails_also_meeting_joint_e110_e111":triple,
            "independently_prepared_fast_airports_all_eligible_cabins":airports,"modeled_eligible_bookings_each_fbo":per_site,
            "network_observed_20_minute_share_assumption":win,
            "network_eligible_annual_bookings":airports*per_site, "independently_eligible_20_minute_departures":round(airports*per_site*win)
        }


def series_backcast():
    previous=0
    for year,forward,both,allthree,sites,panel in (
        (2032,5,3,1,46,0),(2033,18,13,5,110,3),(2034,47,32,17,225,11),
        (2035,101,74,39,390,25),(2036,180,133,76,565,44)
    ):
        steps=forward-round(previous*.96)
        yield {
            "year":year,"qualified_original_view_aircraft":forward,"with_verified_fast_booking_program":both,
            "same_aircraft_already_in_e110_and_e111_scope":allthree,"all_eligible_fast_airports":sites,
            "same_aircraft_contiguous_and_fast_subset":panel,"new_or_requalified_aircraft_this_year":steps,
            "installation_starts_at_92pct_yield":ceil(steps/.92)
        }
        previous=forward


def scope_validation_budget():
    return [
        {"risk":key,"real_committed_program_cash_million_2026":cash}
        for key,cash in (
            ("cooperating OEM / layout and eye-reference engineering",48),
            ("pressure load, fatigue and independently qualified structural campaign",118),
            ("approved design, restrained berth, evacuation and acceptance",73),
            ("prototype and continued airworthiness validation",111),
            ("initial tooling, installation and aftermarket qualification",75),
            ("operational booking trial, audited processing and independence",17),
            ("independently governed contingency and reserves",33)
        )
    ]
