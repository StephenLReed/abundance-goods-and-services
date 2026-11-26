"""Approved E-110 probabilities, fleet backcast, and mode-specific operating sensitivities."""
from math import ceil, comb, log

FIELDS = (
    "representative_program", "type_design_approval", "ordinary_passenger_authority", "cockpit_free_passenger",
    "no_routine_remote", "two_operators_and_50000_lb", "retained_station_ordinary_empty_ordered",
    "one_onboard_ordered", "advanced_two_onboard_ordered", "other_or_absent_ordered", "loaded_remote_cargo",
    "primary_given_early_e037", "primary_given_no_early_e037", "primary_given_actual_authorization",
    "primary_share_of_primary_and_one_pilot"
)
FORECAST = {
    "slow": (16.22,3.11,.60,.253,.043,.052,2.15,10.05,70.97,16.58,29.35,1.20,.17,42.56,2.46),
    "central": (25.43,8.14,2.61,1.563,.387,.484,3.54,16.20,64.36,14.34,43.57,5.00,.88,60.01,8.80),
    "rapid": (37.85,19.11,9.52,7.245,2.364,2.995,5.37,23.84,52.62,10.92,60.59,14.89,3.31,76.12,23.31),
}


def approval_probabilities():
    for name, values in FORECAST.items():
        yield {"case":name, **dict(zip(FIELDS,(f"{x/100:.5f}" for x in values),strict=True))}


def adoption():
    for case, active_market, two, one, backup, strict, no_remote, adjusted_heavier, cargo, airports in (
        ("base", 5300,410,62,0,0,0,0,32,0),
        ("central", 6300,1700,280,0,0,0,0,140,0),
        ("series_high", 7600,3300,940,125,240,180,140,570,52),
        ("central_if_early_ordinary_authority", 6300,1700,280,0,6,0,0,140,4),
    ):
        eligible_hours = strict*400
        completed = round(eligible_hours*.81/1.85)
        yield {
            "case":case,"us_addressable_large_business_aircraft_stock":active_market,
            "active_advanced_two_pilot_aircraft":two,"active_authorized_one_pilot_aircraft":one,
            "active_normally_unoccupied_retained_station":backup,"active_strict_cockpit_free_passenger_aircraft":strict,
            "strict_without_routine_remote_pilot_subset":no_remote,"heavier_two_operator_network_subset":adjusted_heavier,
            "separate_remote_cargo_aircraft_may_overlap_operators":cargo,
            "strict_ordinary_authorized_airports":airports,"strict_annual_block_hours":eligible_hours,
            "strict_annual_completed_ordinary_passenger_legs":completed,
            "strict_500nm_or_longer_passenger_legs":round(completed*.43),
            "passenger_boardings_at_4_8_each_leg":round(completed*4.8),
        }


def backcast():
    active = 0
    for year, target, airports, operators in ((2032,6,3,1),(2033,28,8,3),(2034,70,16,6),(2035,140,31,12),(2036,240,52,23)):
        first = target-round(active*.97)
        yield {
            "year":year,"us_strict_active_series_high":target,"new_or_requalified_active_aircraft":first,
            "gross_production_inputs_at_93pct_yield":ceil(first/.93),
            "approved_airports_available":airports,"ordinary_operators":operators,
            "us_block_hours_if_400_each":target*400,
            "qualified_concurrent_ground_seats_if_14pct_of_active_tails_airborne_at_peak":ceil(target*.14),
            "entry_into_service_timing_assumed_after_design_and_operating_approval":True
        }
        active = target


def intervention_and_exposure():
    for a in (2,4,8):
        for single in (.002,.02):
            independent = sum(comb(a,k)*single**k*(1-single)**(a-k) for k in range(2,a+1))
            yield {
                "simultaneously_monitored_aircraft":a,"per_aircraft_window_hypothesis":single,
                "probability_two_or_more_demands_independent":independent,
                "same_with_common_demand_shock_0_001":.001+.999*independent,
                "distinct_commands_possible_with_one_ready_controller":1,
            }


def exposure_only():
    for n in (50,500,10000,3_000_000):
        yield {
            "exposures":n,"observed_target_events":0,
            "upper_one_sided_95pct_per_exposure_if_independent":1-.05**(1/n),
            "hours_required_for_upper_rate_1e_9_if_zero_and_poisson":ceil(-log(.05)/1e-9)
        }


def aircraft_unit():
    # Utilization and marketed block hours vary independently from qualified crew capacity.
    for label, hours, sold_share, sold_price, crew, ground, maintenance, energy, aircraft_capital in (
        ("advanced_two_pilot_reference",650,.76,14700,2,0,2350,1890,41e6),
        ("one_pilot_reference",650,.76,14200,1,56000,2540,1890,36e6),
        ("remote_dedicated_reference",650,.76,14200,1,245000,2950,1890,51e6),
        ("remote_shared_hypothesis",650,.76,14200,.25,420000,2950,1890,51e6),
        ("strict_low_utilization",440,.75,14200,1,245000,2950,1890,51e6),
        ("strict_later_high_utilization",910,.81,14800,1,245000,2700,1710,51e6)
    ):
        staff=hours/800*1.5*260000*crew+ground
        fixed=750000+aircraft_capital*.102
        flying=hours*(maintenance+energy+365)
        revenue=hours*sold_share*sold_price
        break_even=(fixed+flying+staff)/(hours*sold_share)
        yield {
            "case":label,"aircraft_cost_model_cash_price":round(aircraft_capital),"annual_block_hours":hours,
            "sold_share":sold_share,"sold_hour_price":sold_price,
            "crew_and_incremental_ground_annual":round(staff),"all_other_fixed_and_capital_cash_annual":round(fixed),
            "annual_direct_operating_cash":round(flying),"annual_receipts":round(revenue),
            "required_sold_hour_price_including_capital":round(break_even,2),
            "operating_surplus_after_modeled_capital_charge":round(revenue-staff-fixed-flying)
        }


def launch_project_budget():
    for activity, dollars in (
        ("derivative architecture, type basis and integrated airframe trials",780_000_000),
        ("independent systems assurance and compliance evidence",540_000_000),
        ("ground control engineering and separation/communications tests",420_000_000),
        ("flight testing, airport interfaces and regulator-authorized demonstrations",570_000_000),
        ("industrial tooling and initial supplier capacity",650_000_000),
        ("operating approval, maintenance, training and initial service",260_000_000),
        ("financial contingency and controlled release reserve",380_000_000)
    ):
        yield {"program_area":activity,"real_cost_2026":dollars}


def charter_commercial_path():
    """Illustrate one partner operator with explicit fleet investment and no aircraft resale."""
    for case, start, hours, paid_share, price, annual_new, acquisition in (
        ("base",2044,440,.75,14200,(2,0,1,1,1,0,1,0,0,0),54e6),
        ("central",2040,650,.76,14200,(2,0,1,1,1,1,0,1,0,1),51e6),
        ("series_high",2032,910,.81,14800,(2,2,4,7,8,9,8,7,6,5),46e6),
        ("low_realized_utilization",2043,400,.67,13000,(2,0,0,1,0,0,0,0,0,0),54e6)
    ):
        airframes=0
        operating_setup=24e6
        total=present_value=-operating_setup
        peak=operating_setup
        previous_wc=0
        for op_year,n in enumerate(annual_new,1):
            fleet_years=airframes+.65*n
            airframes+=n
            block=round(fleet_years*hours)
            bills=block*paid_share
            revenue=bills*price
            fixed=fleet_years*(750000+245000)
            crew=block/800*1.5*260000
            direct=block*(2950+1890+365)
            delivery_cash=n*acquisition
            wc=revenue*.08
            cash=revenue-fixed-crew-direct-delivery_cash-(wc-previous_wc)
            previous_wc=wc
            total+=cash
            present_value+=cash/(1.13**op_year)
            peak=max(peak,-total)
            yield {
                "case":case, "calendar_year":start+op_year-1, "operating_year":op_year,
                "current_authority_assumed":True, "new_aircraft":n,"active_fleet":airframes,"block_hours":block,
                "sold_hours":round(bills,2),"sales":round(revenue),"non_capital_operating_cash":round(fixed+crew+direct),
                "aircraft_acquisition_cash":round(delivery_cash),"working_capital":round(wc),
                "net_cash":round(cash),"financing_peak_to_date":round(peak),
                "operator_npv_as_of_paid_launch":round(present_value)
            }
