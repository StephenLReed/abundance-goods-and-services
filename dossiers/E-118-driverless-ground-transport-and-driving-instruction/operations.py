"""E-118 use/stock accounting and physical constraints, weighted independently."""

from dataclasses import dataclass
from math import ceil, floor
from pathlib import Path
from runpy import run_path

REPORT = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance")
UPSTREAM = REPORT / "analysis/driverless-ground-transport-operations.py"
REFERENCE_VMT = 2_924_107_000_000
URBAN_VMT = 2_068_886_000_000
REFERENCE_STOCK = 271_085_742
OCCUPIED_PROXY = REFERENCE_VMT * .95


@dataclass(frozen=True)
class PrivateRamp:
    key: str
    private_sales_m: tuple[float, ...]
    private_new_l4_fraction: tuple[float, ...]
    revised_private_stock_m: tuple[float, ...]
    conversions_m: tuple[float, ...]
    robotaxi_end_m: tuple[float, ...]
    private_new_l4_without_controls: tuple[float, ...]
    excess_use_ratio: float
    eligible_share: float
    activation_share: float
    whole_private_road_legs_fraction_of_activated: float
    fleet_occupied_miles: int
    fleet_share_controls_free: float
    retirement_risk_l4_relative_to_other: float


STOCK = (271.085742,) * 10
ZERO = (0,) * 10
BASE = PrivateRamp(
    "base", (13,)*10, (0,0,0,0,.003,.010,.02,.04,.07,.12), STOCK, ZERO,
    (0.012,.025,.05,.09,.15,.22,.30,.40,.50,.60), (0,0,0,0,.01,.02,.04,.08,.10,.12),
    1.25,.55,.70,.79,20160,.70,1,
)
CENTRAL = PrivateRamp(
    "central", (16.2,)*10, (0,0,0,.006,.014,.035,.065,.13,.24,.36), STOCK,
    (0,0,0,0,0,.02,.04,.11,.19,.28),
    (.025,.05,.085,.14,.23,.35,.52,.73,1,1.25), (0,0,0,0,0,0,0,.003,.011,.04),
    1.35,.72,.84,.86,42000,.83,.9,
)
HIGH = PrivateRamp(
    "series_high", (17,18,20,22,24,25,25,25,25,25), (.035,.14,.42,.72,.90,.96,.98,.99,.99,.99),
    (271,270,269,266,263,260,256,252,248,246),
    (0,0,.35,1.2,2.6,4.2,5.4,6.1,6.5,7.2),
    (.06,.21,.68,1.55,3.10,5.3,8.2,11.4,14.8,17.3),
    (.03,.23,.54,.76,.91,.96,.98,.985,.99,.995),
    1.48,.955,.98,.97,71000,.985,.55,
)


def scope_sensitivities():
    for factor in (.85,.95,1):
        occupied = REFERENCE_VMT * factor
        for miles in (20000,50000,80000):
            count = floor(occupied / (2*miles)) + 1
            yield {
                "occupied_factor":factor,"occupied_proxy_vehicle_miles":round(occupied),
                "actual_occupied_miles_per_shared_vehicle_year":miles,"minimum_shared_equivalent_for_strict_50_percent":count,
                "illustrative_capital_if_65000_each":count*65000,"urban_share_for_50_percent_if_equal_occupancy":round(.5*REFERENCE_VMT/URBAN_VMT,5),
                "urban_share_for_70_percent_if_equal_occupancy":round(.7*REFERENCE_VMT/URBAN_VMT,5),
            }


def source_comparison():
    source = run_path(str(UPSTREAM))
    for label,c in source["CASES"].items():
        share,occupied,mode,trip,fleet = source["rollout"](c)
        yield {
            "source_illustration":label,"private_l4_equipped_equivalent_count":round(share*REFERENCE_STOCK),
            "shared_fleet_active_end_units":round(c.fleet_million*1e6),"shared_vehicle_occupied_miles_each":round(occupied,2),
            "shared_driverless_mile_fraction":round(fleet,7),"driverless_occupied_mile_fraction":round(mode,7),
            "approximate_any_part_driverless_extrapolated_person_trip_fraction_in_source":round(trip,7),
        }


def national_ramp(case, *, denominator_bump=0, delay_conversions=False, slow_assembly=False, induced_only_manual=False):
    previous_private = REFERENCE_STOCK/1e6
    private_controlled = private_no_controls = prior_fleet = 0
    never_converted = 0
    for i, year in enumerate(range(2027,2037)):
        stock = case.revised_private_stock_m[i]
        opening_no_controls = private_no_controls
        sales = case.private_sales_m[i]
        basic_stock = previous_private-private_controlled-private_no_controls
        retire = previous_private+sales-stock
        assert 0 <= retire <= previous_private
        l4 = private_controlled+private_no_controls
        effective_weight = basic_stock + l4*case.retirement_risk_l4_relative_to_other
        retire_l4 = min(l4, max(retire-basic_stock, retire*l4*case.retirement_risk_l4_relative_to_other/effective_weight))
        retired_private_eligible = retire_l4/l4 if l4 else 0
        private_controlled *= 1-retired_private_eligible
        private_no_controls *= 1-retired_private_eligible
        new_qualified = sales * case.private_new_l4_fraction[i]
        if slow_assembly:
            new_qualified = min(new_qualified, 13.6)
        new_free = new_qualified*case.private_new_l4_without_controls[i]
        private_no_controls += new_free
        previously_unqualified_remaining = basic_stock-(retire-retire_l4)
        conversions = min(case.conversions_m[i], previously_unqualified_remaining)
        conversions = min(conversions, 1.6) if delay_conversions else conversions
        private_controlled += new_qualified-new_free+conversions
        assert 0 <= private_controlled+private_no_controls <= stock
        available_fleet = case.robotaxi_end_m[i]
        if slow_assembly:
            available_fleet = min(available_fleet,prior_fleet*.90+1.2)
        new_fleet = available_fleet-prior_fleet*.90
        # Use average active exposure during calendar year rather than the year-end count.
        shared_exposure_m = (prior_fleet + available_fleet)/2
        assert 0 <= new_fleet <= available_fleet
        occupied_scope = OCCUPIED_PROXY*(1+denominator_bump)
        shared_miles = min(occupied_scope,shared_exposure_m*1e6*case.fleet_occupied_miles)
        installed_equiv = private_controlled+private_no_controls
        equipped_exposure = (installed_equiv+l4)/2
        private_stock_exposure = (previous_private+stock)/2
        installed_fraction = equipped_exposure/private_stock_exposure
        share = installed_fraction*case.excess_use_ratio/(1+installed_fraction*(case.excess_use_ratio-1))
        addressable_miles = OCCUPIED_PROXY if induced_only_manual else occupied_scope
        private_miles = (addressable_miles-shared_miles)*share*case.eligible_share*case.activation_share
        controls_free_exposure = (opening_no_controls+private_no_controls)/2
        fully_free = (private_miles*(controls_free_exposure/equipped_exposure if equipped_exposure else 0)
                      + shared_miles*case.fleet_share_controls_free)
        assisted = occupied_scope-shared_miles-private_miles
        private_person_trips = (occupied_scope-shared_miles)*1.5/10
        shared_person_trips = shared_miles*1.55/5
        whole_road_trip_proxy = (shared_person_trips*.985 + private_miles*.15*case.whole_private_road_legs_fraction_of_activated)/(shared_person_trips+private_person_trips)
        never_converted += conversions
        yield {
            "year":year,"case":case.key,"new_private_vehicles_count":round(sales*1e6),
            "actual_new_private_l4_with_separate_authority":round(new_qualified*1e6),
            "retired_private_units_all_technology":round(retire*1e6),"net_private_stock_excluding_fleet":round(stock*1e6),
            "converted_eligible_existing_vehicle_units":round(conversions*1e6),
            "cumulative_gross_conversions_already_in_private_stock":round(never_converted*1e6),
            "private_l4_eligible_stock_end":round(installed_equiv*1e6),
            "private_l4_qualified_year_exposure":round(equipped_exposure*1e6),
            "private_l4_stock_with_conventional_controls_end":round(private_controlled*1e6),
            "shared_fleets_new_vehicles_including_replacements":round(new_fleet*1e6),"shared_vehicles_end":round(available_fleet*1e6),
            "shared_calendar_year_vehicle_exposure":round(shared_exposure_m*1e6),
            "all_new_us_deliveries_across_disjoint_private_and_shared":round((sales+new_fleet)*1e6),
            "occupied_scope_miles":round(occupied_scope),"shared_occupied_driverless_miles":round(shared_miles),
            "private_occupied_driverless_miles":round(private_miles),"other_occupied_miles":round(assisted),
            "national_fraction_occupied_driverless":round((shared_miles+private_miles)/occupied_scope,6),
            "estimated_fraction_credited_miles_controls_free":round(fully_free/(shared_miles+private_miles),6) if shared_miles+private_miles else 0,
            "illustrative_whole_person_trip_fraction":round(whole_road_trip_proxy,6),
        }
        previous_private, prior_fleet = stock,available_fleet


def series_stress():
    experiments = (
        ("series_design",HIGH,{}),("ten_percent_more_occupied_miles",HIGH,{"denominator_bump":.10}),
        ("ten_percent_extra_all_human_miles",HIGH,{"denominator_bump":.10,"induced_only_manual":True}),
        ("qualified_physical_assembly_limited",HIGH,{"slow_assembly":True}),
        ("older_platform_conversions_delayed",HIGH,{"delay_conversions":True}),
    )
    for label,case,args in experiments:
        r = list(national_ramp(case,**args))[-1]
        yield {"stress":label,**r}


def fleet_operating_cost():
    for label,total,occupied,seats,price,capital,insurance,staff,power in (
        ("source_low",40000,.45,1.25,.95,65000,12000,15000,.25),
        ("source_middle",80000,.60,1.45,.95,65000,12000,15000,.25),
        ("source_high",100000,.70,1.60,.95,65000,12000,15000,.25),
        ("rural_weekday_flex",39500,.56,1.3,.85,69000,11100,19500,.28),
        ("same_run_rate_qualified_depot_robotics",80000,.60,1.45,.85,57000,12000,11100,.23),
    ):
        annual = capital*.08/(1-1.08**-5) + insurance+staff+power*total
        useful = total*occupied*seats
        yield {
            "scenario":label,"annual_total_vehicle_miles":total,"passenger_occupied_share":occupied,
            "average_people_when_occupied":seats,"annual_passenger_miles":round(useful),
            "annual_cost":round(annual),"cost_per_passenger_mile":round(annual/useful,3),
            "cost_per_occupied_vehicle_mile":round(annual/(total*occupied),3),
            "contribution_at_stated_price_per_passenger_mile":round(price*useful-annual),
        }


def physical_fleet_requirements():
    row = list(national_ramp(HIGH))[-1]
    occupied = row["shared_occupied_driverless_miles"]
    fleet = row["shared_vehicles_end"]
    for filled,electricity,bay_use in ((.71,.27,.33),(.70,.28,.25),(.57,.33,.21)):
        total_miles = occupied/filled
        grid_kwh = total_miles*electricity/.91
        yield {
            "shared_fleet_calendar_year_occupied_miles":occupied,"total_miles_all_fleet_duty_including_empty":round(total_miles),
            "empty_miles":round(total_miles-occupied),"end_of_year_fleet_units":fleet,
            "per_mile_delivered_kwh":electricity,"estimated_annual_grid_twh":round(grid_kwh/1e9,2),
            "assumed_100kw_active_charge_bay_utilization":bay_use,
            "100kw_charging_equivalents_at_91_percent_grid_to_battery":ceil(grid_kwh/(100*8760*bay_use)),
            "replacement_value_at_38000_per_unit":fleet*38000,"replacement_value_at_65000_per_unit":fleet*65000,
        }


def mobility_access_funding():
    for name, people, trips, per_ride, yearly_access, private_fraction in (
        ("base_targeted_access",400000,72,21,126,.45),
        ("central_human_supervised_mixed_service",870000,96,18,150,.42),
        ("series_high_access_and_independent_measurement",1400000,120,14,185,.39),
        ("series_delayed_physical_automation",1400000,120,18,218,.39),
    ):
        gross=people*(trips*per_ride+yearly_access)
        cost_data=48000000 if name.startswith("series") else 26000000
        yield {
            "case":name,"people_receiving_contractual_coverage":people,"covered_one_way_trips_each_year":trips,
            "direct_ride_cost_per_person_trip":per_ride,"coverage_driver_dispatch_and_access_cash_per_user":yearly_access,
            "gross_annual_contract_cost":gross,"participant_employer_or_insurer_payments":round(gross*private_fraction),
            "required_remaining_procurement_for_covered_transport":round(gross*(1-private_fraction)),
            "additional_measurement_and_independent_service_audit":cost_data,
            "total_annual_pooled_funding_including_measurement":round(gross*(1-private_fraction))+cost_data,
        }
