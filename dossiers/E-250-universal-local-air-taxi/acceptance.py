"""Initial local route and original rider-month proof gates."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Leg:
    movement_id: str
    distance_air_endpoints_statute_miles: float
    actual_destination_or_return_and_authorized_people_carriage: bool
    independently_funded_and_actual_passenger_manifest: bool
    no_active_or_standby_pilot_aboard: bool
    independently_verified_powered_lift: bool
    door_minutes: float
    inside_original_seven_day_window: bool


@dataclass(frozen=True)
class RoundTrip:
    original_resident_id: str
    opportunity_month: str
    outward: Leg
    returning: Leg
    no_air_charge_mandatory_booking_or_accessibility_fee: bool
    accessible_feeder_and_ordinary_local_destination: bool
    no_compulsory_feeder_charge: bool

    def qualifies(self, *, clock=False, strict_feeder=False, pilotless=False, powered_lift=False):
        legs = (self.outward, self.returning)
        return (self.no_air_charge_mandatory_booking_or_accessibility_fee
                and self.accessible_feeder_and_ordinary_local_destination
                and self.outward.movement_id != self.returning.movement_id
                and (not strict_feeder or self.no_compulsory_feeder_charge)
                and all(0 < leg.distance_air_endpoints_statute_miles <= 50
                        and leg.actual_destination_or_return_and_authorized_people_carriage
                        and leg.independently_funded_and_actual_passenger_manifest
                        and (not pilotless or leg.no_active_or_standby_pilot_aboard)
                        and (not powered_lift or leg.independently_verified_powered_lift)
                        and (not clock or isfinite(leg.door_minutes) and 0 < leg.door_minutes <= 120
                             and leg.inside_original_seven_day_window) for leg in legs))
