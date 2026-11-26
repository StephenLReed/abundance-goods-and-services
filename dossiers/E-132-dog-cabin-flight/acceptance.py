"""Resolve companion role, transport, welfare and equipment from independent records."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


FLIGHT_END = datetime(2037, 1, 1, tzinfo=timezone.utc)
EVIDENCE_END = datetime(2038, 10, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Assessment:
    observed: datetime
    signed: datetime
    veterinarian: str
    mode: str
    criteria_met: bool | None

    def valid(self, earliest, latest, allow_remote=False):
        return (
            bool(self.veterinarian) and self.mode in ({"direct", "authorized_remote"} if allow_remote else {"direct"})
            and earliest <= self.observed <= latest and self.observed <= self.signed < EVIDENCE_END
        )


@dataclass(frozen=True)
class PatchEvidence:
    valid_canine_transdermal_product: bool
    verified_systemic_exposure_and_safety: bool
    validated_canine_motion_vomiting_efficacy: bool
    authorized_by_mission_veterinarian_and_operator: bool
    used_on_this_flight: bool

    def qualifies(self):
        return all(vars(self).values())


@dataclass(frozen=True)
class Attempt:
    flight_id: str
    dog_id: str
    kg_at_manifest: float
    mission_return: datetime | None
    launched: datetime | None
    orbit_duration_hours: float | None
    evidence_date: datetime
    independently_verified_companion_role_and_trip: bool
    us_operator_authorized_private_occupied_flight: bool
    documented_completed_safe_return: bool | None
    prospective_welfare_criteria_and_clearance: bool
    preflight: Assessment | None
    inflight: Assessment | None
    returned: Assessment | None
    followup: Assessment | None
    in_flight_remote_authority: bool = False
    verified_high_load_body_restraint: bool = False
    independently_observed_coast_feeding_and_water: bool = False
    verified_lick_pouch_and_valve_used: bool = False
    verified_secondary_garment_clip_with_independent_body_support: bool = False
    patch: PatchEvidence | None = None

    def companion_trip(self):
        if not (self.flight_id and self.dog_id and 10 <= self.kg_at_manifest <= 30
                and self.evidence_date < EVIDENCE_END and self.us_operator_authorized_private_occupied_flight):
            return "out_of_scope"
        if self.documented_completed_safe_return is False:
            return "not_met"
        if not all((self.independently_verified_companion_role_and_trip, self.launched, self.mission_return,
                    self.orbit_duration_hours is not None, self.documented_completed_safe_return)):
            return "unresolved"
        if not (self.launched < self.mission_return < FLIGHT_END
                and 24 <= self.orbit_duration_hours <= (self.mission_return-self.launched).total_seconds()/3600):
            return "not_met"
        return "pass"

    def documented_welfare(self):
        trip = self.companion_trip()
        if trip != "pass":
            return trip
        if not self.prospective_welfare_criteria_and_clearance:
            return "unresolved"
        first_record = datetime.min.replace(tzinfo=timezone.utc)
        launch, end = self.launched, self.mission_return
        observed = (
            (self.preflight, first_record, launch, False),
            (self.inflight, launch, end, self.in_flight_remote_authority),
            (self.returned, end, end + timedelta(hours=48), False),
            (self.followup, end + timedelta(days=7), end + timedelta(days=30), False),
        )
        valid = [item.valid(a, b, allow_remote) if item is not None else False
                 for item, a, b, allow_remote in observed]
        if any(okay and item.criteria_met is False for (item, *_), okay in zip(observed, valid)):
            return "not_met"
        if not all(valid) or any(item.criteria_met is not True for item, *_ in observed):
            return "unresolved"
        return "pass"

    def supported_equipment(self):
        return (self.documented_welfare() == "pass" and self.verified_high_load_body_restraint
                and self.independently_observed_coast_feeding_and_water)

    def supported_with_patch(self):
        return self.supported_equipment() and self.patch is not None and self.patch.qualifies()

    def exact_depicted_equipment(self):
        return (self.supported_with_patch() and self.verified_lick_pouch_and_valve_used
                and self.verified_secondary_garment_clip_with_independent_body_support)


@dataclass(frozen=True)
class EarthCare:
    opportunity_id: str
    dog_id: str
    eligible_human_trip_opportunity_verified: bool
    documented_trusted_care: bool
    dog_remained_on_earth_verified: bool

    def counts(self):
        return (bool(self.opportunity_id) and bool(self.dog_id) and self.eligible_human_trip_opportunity_verified
                and self.documented_trusted_care and self.dog_remained_on_earth_verified)


def resolve(attempts, earth_care=(), *, record_complete=False):
    keys = {(a.flight_id, a.dog_id) for a in attempts}
    if len(keys) != len(attempts):
        raise ValueError("Resolve duplicate records before counting animal-mission exposures.")
    trips = defaultdict(list)
    for case in attempts:
        if case.companion_trip() != "out_of_scope":
            trips[case.flight_id].append(case)
    relevant = [case for mission in trips.values() for case in mission]
    welfare = [case for case in relevant if case.documented_welfare() == "pass"]
    completed = [case for case in relevant if case.companion_trip() == "pass"]
    pending = [case for case in relevant if case.documented_welfare() == "unresolved"]
    exposed_ids = {(case.flight_id, case.dog_id) for case in relevant if case.launched is not None}
    unresolved_ids = {(case.flight_id, case.dog_id) for case in relevant if case.companion_trip() == "unresolved"}

    def status(passes, possible=False):
        return "pass" if passes else "unresolved" if (not record_complete or possible) else "not_met"

    return {
        "welfare_documented": status(welfare, pending),
        "supported_equipment_matches": sum(case.supported_equipment() for case in welfare),
        "supported_with_validated_patch_matches": sum(case.supported_with_patch() for case in welfare),
        "exact_depicted_kit_matches": sum(case.exact_depicted_equipment() for case in welfare),
        "qualifying_flights": len({case.flight_id for case in welfare}),
        "qualifying_distinct_dogs": len({case.dog_id for case in welfare}),
        "repeat_welfare_documented": status(len({case.flight_id for case in welfare}) >= 2,
            len({case.flight_id for case in welfare + pending}) >= 2),
        "in_scope_records": len(relevant),
        "attempted_animal_missions": len(exposed_ids),
        "verified_completed_animal_missions": len(completed),
        "completed_without_verified_welfare": sum(case.documented_welfare() != "pass" for case in completed),
        "completed_with_adverse_welfare": sum(case.documented_welfare() == "not_met" for case in completed),
        "earth_care_ordered_matches": len({(case.opportunity_id, case.dog_id) for case in earth_care
                                             if case.counts() and (case.opportunity_id, case.dog_id)
                                             not in exposed_ids | unresolved_ids}),
    }
