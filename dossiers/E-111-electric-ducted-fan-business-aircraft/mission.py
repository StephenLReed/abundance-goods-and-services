"""Transparent fixed-gross E-111 mission and airport economics screen."""
from dataclasses import dataclass, replace

G = 9.80665
METRES_PER_NMI = 1852
JOULES_PER_KWH = 3.6e6


@dataclass(frozen=True)
class Design:
    gross_kg: float = 30000
    payload_kg: float = 600
    fixed_empty_fraction: float = .62
    lift_drag: float = 16
    propulsive_efficiency: float = .77
    electric_efficiency: float = .91
    climb_efficiency: float = .77
    speed_kt: float = 340
    climb_m: float = 8000
    hotel_kw: float = 60
    ground_kwh: float = 100
    usable_charge: float = .85
    end_of_life_fraction: float = .85
    alternate_nmi: float = 100
    hold_hours: float = .75

    @property
    def allocation_kg(self):
        return self.gross_kg*(1-self.fixed_empty_fraction)-self.payload_kg

    @property
    def cruise_kwh_per_nmi(self):
        conversion = self.lift_drag*self.propulsive_efficiency*self.electric_efficiency*JOULES_PER_KWH
        return self.gross_kg*G*METRES_PER_NMI/conversion+self.hotel_kw/self.speed_kt

    @property
    def power_kw(self):
        return self.cruise_kwh_per_nmi*self.speed_kt

    def mission(self, distance, headwind=0):
        climb_kwh = self.gross_kg*G*self.climb_m/(self.climb_efficiency*self.electric_efficiency*JOULES_PER_KWH)
        trip = self.ground_kwh+climb_kwh+self.cruise_kwh_per_nmi*distance*self.speed_kt/(self.speed_kt-headwind)
        reserve = self.cruise_kwh_per_nmi*(self.alternate_nmi+self.hold_hours*self.speed_kt)
        return trip, trip+reserve


REFERENCE = Design()
FAVORABLE = replace(REFERENCE, fixed_empty_fraction=.54, lift_drag=21, propulsive_efficiency=.86,
                   electric_efficiency=.95, climb_efficiency=.85, speed_kt=270, climb_m=7000, hotel_kw=45)


def mission_table():
    for name, aircraft in (
        ("representative",REFERENCE),("favorable",FAVORABLE),
        ("minimum_30000_lb_gross",replace(REFERENCE,gross_kg=13608)),
        ("representative_zero_alternate",replace(REFERENCE,alternate_nmi=0)),
    ):
        for distance in (500,1000,1500):
            for wind in (0,50):
                trip,total=aircraft.mission(distance,wind)
                required=total/(aircraft.usable_charge*aircraft.end_of_life_fraction)
                yield {
                    "profile":name,"destination_nmi":distance,"outbound_headwind_kt":wind,"gross_kg":aircraft.gross_kg,
                    "energy_system_mass_allocation_kg":round(aircraft.allocation_kg),
                    "cruise_kw":round(aircraft.power_kw),"illustrative_peak_kw":round(aircraft.power_kw*2),
                    "bus_trip_kwh":round(trip,2),"bus_trip_and_reserves_kwh":round(total,2),
                    "nominal_required_pack_kwh_no_thermal_geometry_credit":round(required,2),
                    "installed_specific_energy_threshold_wh_per_kg":round(required*1000/aircraft.allocation_kg,2),
                }


def power_architecture_table():
    for distance in (500,1000,1500):
        trip, total=REFERENCE.mission(distance)
        for name,hv,eta,fraction,kwkg,density in (
            ("liquid_hydrogen_rated_plant",33.3,.52,.30,1.8,70.8),
            ("liquid_hydrogen_heavier_plant",33.3,.52,.30,1.0,70.8),
            ("liquid_hydrogen_heavier_tank",33.3,.52,.20,1.8,70.8),
            ("liquid_fuel_series_turbogenerator",12,.36,.90,3,800),
        ):
            nominal=REFERENCE.power_kw*1.25
            buffer=(REFERENCE.power_kw*2-nominal)*.1/(.4*.8)
            fuel=1.05*total/(hv*eta)
            planned_burn=1.05*trip/(hv*eta)
            system=fuel/fraction+nominal/kwkg+buffer
            yield {
                "source":name,"destination_nmi":distance,"reserves_included_in_dispatch_fuel_kg":round(fuel,2),
                "nominal_trip_fuel_burn_without_reserve_use_kg":round(planned_burn,2),
                "dispatch_liquid_only_cubic_metres":round(fuel/density,3),
                "filled_tank_assigned_kg":round(fuel/fraction,2),"installed_power_plant_kg":round(nominal/kwkg,2),
                "modeled_buffer_kg":round(buffer,2),"complete_source_kg_before_additional_margin":round(system,2),
                "mass_limit_kg":round(REFERENCE.allocation_kg),"preliminary_source_mass_pass":system<=REFERENCE.allocation_kg,
                "nominal_source_loss_power_mw":round(nominal*(1/eta-1)/1000,3)
            }


def battery_range():
    for label,d in (("representative",REFERENCE),("favorable",FAVORABLE)):
        ground_reserve=d.mission(0)[1]
        for pack in (293,462,639,750,1000,1650,2550):
            available=d.allocation_kg*pack*d.usable_charge*d.end_of_life_fraction/1000
            yield {
                "profile":label,"qualified_aircraft_pack_wh_per_kg_hypothesis":pack,
                "bus_usable_at_eol_kwh":round(available,2),
                "still_air_range_after_model_reserves_nmi":round((available-ground_reserve)/d.cruise_kwh_per_nmi,2)
            }


def airport_turn():
    for distance in (500,1000,1500):
        trip, total = REFERENCE.mission(distance)
        for name,bays,turn_hours,sessions,rate,peak_charge,life,pack_price in (
            ("light_dedicated_ramp",1,1.5,125,.16,16,1250,215),
            ("reference_four_simultaneous_bays",4,1,480,.14,22,1700,205),
            ("spread_dispatch_utilized",4,1.25,800,.11,14,2200,168),
        ):
            nominal_pack=total/(REFERENCE.usable_charge*REFERENCE.end_of_life_fraction)
            grid=trip/.94
            draw=grid/turn_hours
            demand_cost=bays*draw*peak_charge
            yield {
                "case":name,"destination_nmi":distance,"simultaneous_bays":bays,"assumed_trips_served_per_month":sessions,
                "minutes_allowed":round(turn_hours*60),"grid_kwh_delivered_to_replace_each_trip":round(grid,1),
                "average_kw_each_bay":round(draw,1),"aggregate_average_kw":round(bays*draw,1),
                "energy_dollars_each_trip":round(grid*rate,2),"demand_charge_assigned_each_trip":round(demand_cost/sessions,2),
                "illustrative_pack_replacement_dollars_per_trip":round(nominal_pack*pack_price/life,2),
                "power_energy_and_pack_dollars_each_trip_before_other_costs":round(grid*rate+demand_cost/sessions+nominal_pack*pack_price/life,2)
            }


def fuel_prices():
    rows = [r for r in power_architecture_table() if r["source"] in ("liquid_hydrogen_rated_plant","liquid_fuel_series_turbogenerator")]
    for row in rows:
        hydrogen=row["source"]=="liquid_hydrogen_rated_plant"
        for label,rate in zip(("low","reference","high"),(6,10,17) if hydrogen else (.83,1.15,1.62),strict=True):
            yield {
                "source":row["source"],"destination_nmi":row["destination_nmi"],"scenario":label,
                "hypothetical_delivered_dollars_kg":rate,
                "nominal_flight_fuel_cash_reserve_unspent":round(rate*row["nominal_trip_fuel_burn_without_reserve_use_kg"],2)
            }


def block_hour_economics():
    fuel = {(r["source"],r["destination_nmi"]):r["nominal_flight_fuel_cash_reserve_unspent"]
            for r in fuel_prices() if r["scenario"]=="reference"}
    bat = {r["destination_nmi"]:r["power_energy_and_pack_dollars_each_trip_before_other_costs"]
           for r in airport_turn() if r["case"]=="reference_four_simultaneous_bays"}
    for label,cost,backstop,maintenance,airport,energy in (
        ("quiet_current_type",41e6,560000,2440,980,2450),
        ("turbogenerator_conditioned_500_nm",48.6e6,625000,2810,1100,fuel["liquid_fuel_series_turbogenerator",500]),
        ("hydrogen_500_nm",57.8e6,800000,3250,1440,fuel["liquid_hydrogen_rated_plant",500]),
        ("battery_at_500_nm_pack_threshold",60.2e6,870000,2900,1320,bat[500])
    ):
        for planned_hours,sold_fraction in ((550,.74),(850,.79)):
            leg_length=1.95
            fixed=cost*.102+backstop
            operating=planned_hours*(maintenance+airport)+planned_hours/leg_length*energy+660000
            yield {
                "scope":label,"annual_block_hours":planned_hours,"sold_hour_fraction":sold_fraction,
                "modeled_energy_and_pack_per_trip":round(energy,2),"annual_fixed_and_capital_cash":round(fixed),
                "annual_flight_and_regular_crew_cost":round(operating),
                "break_even_per_sold_hour":round((operating+fixed)/(planned_hours*sold_fraction),2)
            }
