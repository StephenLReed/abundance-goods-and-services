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


def verified_redeemed_rights(records, original_rights, **variant):
    """Credit at most one completed qualifying return to each preregistered resident-month."""
    return len({(r.original_resident_id, r.opportunity_month) for r in records
                if (r.original_resident_id, r.opportunity_month) in original_rights and r.qualifies(**variant)})


@dataclass(frozen=True)
class Area:
    geography: str
    original_weight: int
    verified_lower: float
    verified_upper: float
    twelve_month_linked_actual_and_reserved_supply: bool


def nationwide(areas, all_age_legal_funded_coverage, *, national_min=.80, territorial_min=None):
    divisions = {"NE", "MA", "ENC", "WNC", "SA", "ESC", "WSC", "MT", "PAC"}
    territories = {"PR", "GU", "VI", "AS", "MP"}
    if not all_age_legal_funded_coverage:
        return "fails"
    if (len(areas) != 14 or {r.geography for r in areas} != divisions | territories
            or any(not (r.original_weight > 0 and 0 <= r.verified_lower <= r.verified_upper <= 1
                        and r.twelve_month_linked_actual_and_reserved_supply) for r in areas)):
        return "unresolved"
    total = sum(r.original_weight for r in areas)
    lower = sum(r.original_weight * r.verified_lower for r in areas) / total
    upper = sum(r.original_weight * r.verified_upper for r in areas) / total
    floors = [(r, .5 if r.geography in divisions else territorial_min) for r in areas
              if r.geography in divisions or territorial_min is not None]
    if upper < national_min or any(r.verified_upper < cut for r, cut in floors):
        return "fails"
    if lower >= national_min and all(r.verified_lower >= cut for r, cut in floors):
        return "qualifies"
    return "unresolved"
