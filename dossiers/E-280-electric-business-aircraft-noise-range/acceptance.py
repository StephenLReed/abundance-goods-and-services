"""Initial scoring for repeat loaded service and independent acoustic evidence."""

from dataclasses import dataclass
from datetime import date
from math import comb, isfinite

PHASES=("takeoff","arrival")


@dataclass(frozen=True)
class PassengerLeg:
    original_id: str
    tail: str
    origin: str
    destination: str
    departure: date
    ordinary_domestic_ifr_paid_or_ordinary_passenger_service: bool
    authorized_approved_airframe: bool
    great_circle_route_distance_nmi: float
    passengers: int
    baggage_inclusive_kg: int
    reserves_fully_verified_and_met: bool
    stand_to_stand_without_onboard_pilot: bool


@dataclass(frozen=True)
class AcousticReport:
    airport: str
    phase: str
    receptor_class: str
    original_flight_pair_ids: frozenset[str]
    observed_tails: frozenset[str]
    reduction_LAmax_lower: float
    reduction_SEL_lower: float
    defensible_reference_and_matched_loaded_conditions: bool
    unknown_pairs_zero_credit_in_primary: bool
    independently_clustered_flight_level_difference: bool
    independent_absolute_observations: int
    above_cap_including_missing: int
    cap_90th_percentile_upper_dba: float
    fixed_500m_location_and_matched_altitude: bool

    def relative(self):
        return (len(self.original_flight_pair_ids)>=10 and self.reduction_LAmax_lower>=5 and self.reduction_SEL_lower>=5
                and self.defensible_reference_and_matched_loaded_conditions and self.unknown_pairs_zero_credit_in_primary
                and self.independently_clustered_flight_level_difference)

    def absolute(self):
        return (self.relative() and 0<=self.above_cap_including_missing<=self.independent_absolute_observations
                and sum(comb(self.independent_absolute_observations,k)*.1**k*
                        .9**(self.independent_absolute_observations-k)
                        for k in range(self.above_cap_including_missing+1))<=.05
                and self.cap_90th_percentile_upper_dba<=65
                and self.fixed_500m_location_and_matched_altitude)


def meets_exterior(reports,receptors,actual_tails,absolute=False):
    if not reports or not receptors or len(actual_tails)<2:
        return False
    airports={row.airport for row in reports}
    if len(airports)<2 or len(reports)!=len(airports)*len(PHASES)*len(receptors):
        return False
    grid={(r.airport,r.phase,r.receptor_class):r for r in reports}
    for phase in PHASES:
        for receptor in receptors:
            rows=tuple(grid.get((a,phase,receptor)) for a in airports)
            if any(r is None or not (r.absolute() if absolute else r.relative()) for r in rows):
                return False
            if len(set().union(*(r.original_flight_pair_ids for r in rows)))<30:
                return False
            if not actual_tails<=set().union(*(r.observed_tails for r in rows)):
                return False
    return True


@dataclass(frozen=True)
class AircraftProgram:
    seats: int
    mtow_lb: int
    authorized_us_civil_version_identical: bool
    net_electric_ducted_thrust_share_in_each_phase: tuple[float,float,float]
    no_routine_direct_thrust_mode: bool
    baseline_legs: tuple[PassengerLeg,...]
    independent_valid_cruise_and_loaded_positions: bool
    original_passenger_row_continuous_LAeq: dict[str,tuple[float,float,float]]
    no_installed_flight_controls_or_station_and_authority: bool

    def qualifying_tails(self,distance,electric=True,crewless=False):
        data=self.baseline_legs
        if not (self.seats>=9 and self.mtow_lb>=30000 and self.authorized_us_civil_version_identical
                and (not electric or len(self.net_electric_ducted_thrust_share_in_each_phase)==3
                     and all(.95<=share<=1 for share in self.net_electric_ducted_thrust_share_in_each_phase)
                     and self.no_routine_direct_thrust_mode)
                and self.independent_valid_cruise_and_loaded_positions
                and (not crewless or self.no_installed_flight_controls_or_station_and_authority)
                and len({row.original_id for row in data})==len(data)):
            return frozenset()
        counted=tuple(row for row in data if row.departure.year==2036 and row.authorized_approved_airframe
                     and row.ordinary_domestic_ifr_paid_or_ordinary_passenger_service)
        tails=frozenset(row.tail for row in counted)
        if (len(counted)<50 or len(tails)<2 or any(not row.reserves_fully_verified_and_met for row in counted)
                or any(len(self.original_passenger_row_continuous_LAeq.get(tail,()))!=3
                       or not all(isfinite(reading) and reading<=55
                                  for reading in self.original_passenger_row_continuous_LAeq[tail]) for tail in tails)
                or sum(row.great_circle_route_distance_nmi>=distance and row.passengers>=6
                       and row.baggage_inclusive_kg>=100*row.passengers for row in counted)<10
                or crewless and (len({s for row in counted for s in (row.origin,row.destination)})<3
                                 or any(not row.stand_to_stand_without_onboard_pilot for row in counted))):
            return frozenset()
        return tails
