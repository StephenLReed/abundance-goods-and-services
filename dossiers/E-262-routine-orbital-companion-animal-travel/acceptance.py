"""E-262 qualification over original booking and animal-exposure records."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys


def load_single_flight_protocol():
    file = Path(__file__).resolve().parent.parent / "E-132-dog-cabin-flight" / "acceptance.py"
    name = "e132_companion_flight_acceptance"
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


single_flight = load_single_flight_protocol()
YEAR_START = datetime(2036, 1, 1, tzinfo=timezone.utc)
YEAR_END = datetime(2037, 1, 1, tzinfo=timezone.utc)
END_OF_EVIDENCE = datetime(2038, 10, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Booking:
    booking_id: str
    flight_id: str
    operator_id: str
    ordinary_programme_id: str
    booked_account_id: str
    dog_id: str
    evidence_date: datetime
    disposition: str
    ordinary_terms_and_open_eligibility_verified: bool
    independent_audit_through_followup: bool
    welfare: single_flight.Attempt | None = None
    isolation: str = ""
    coast_and_recovery_process_verified: bool = False
    unresolved_severe_outcome: bool = False
    old_dog_age_function_and_fitness_verified: bool = False
    itinerary_phase_and_actual_exposure_verified: bool = False
    observed_exposure_start: datetime | None = None

    def exposure(self):
        return self.observed_exposure_start or (self.welfare.launched if self.welfare else None)


    def accepted(self):
        return (self.disposition == "transport_completed" and self.welfare is not None
                and self.flight_id == self.welfare.flight_id and self.dog_id == self.welfare.dog_id
                and bool(self.booked_account_id) and self.evidence_date < END_OF_EVIDENCE
                and self.ordinary_terms_and_open_eligibility_verified and self.independent_audit_through_followup
                and self.coast_and_recovery_process_verified and self.itinerary_phase_and_actual_exposure_verified
                and not self.unresolved_severe_outcome
                and self.welfare.documented_welfare() == "pass")


@dataclass(frozen=True)
class Service:
    operator_id: str
    ordinary_programme_id: str
    original_requests_and_exposures_audited: bool
    ordinary_service_criteria_remained_open_and_reproducible: bool
    severe_case_denominator_and_dispositions_audited: bool
    independently_verified_operating_control_id: str = ""

    def is_released(self):
        return all((self.operator_id, self.ordinary_programme_id, self.original_requests_and_exposures_audited,
                    self.ordinary_service_criteria_remained_open_and_reproducible,
                    self.severe_case_denominator_and_dispositions_audited))


@dataclass(frozen=True)
class EarthCase:
    flight_id: str
    individual_dog: str
    customer_id: str
    operator_and_programme: tuple[str, str]
    human_flight_return: datetime
    evidence_date: datetime
    comparable_occupied_orbit_verified: bool
    trusted_earth_care_verified_with_before_and_after_welfare: bool
    human_orbit_duration_hours: float
    otherwise_eligible_dog_verified: bool


def lookback_two_years(date):
    try:
        return date.replace(year=date.year - 2)
    except ValueError:
        return date.replace(year=date.year - 2, day=28)


def matching_windows(rows, date_of, identity_of, unresolved_exposures=()):
    """Enumerate 24 calendar month windows ending in 2036 at material boundary dates."""
    signs = {YEAR_START} | {date_of(row) for row in rows if YEAR_START <= date_of(row) < YEAR_END}
    for end in sorted(signs):
        opening = lookback_two_years(end)
        if any(when is None or opening < when <= end for when in unresolved_exposures):
            continue
        selected = [row for row in rows if opening < date_of(row) <= end]
        # Multiple animals on the same flight remain exposures and count as one flight.
        flights, dogs, accounts = zip(*(identity_of(row) for row in selected)) if selected else ((), (), ())
        if len(set(flights)) >= 3 and len(set(dogs)) >= 2 and len(set(accounts)) >= 2:
            yield selected, len(set(flights))


def flight_identity(row):
    return row.flight_id, row.dog_id, row.booked_account_id


def trip_date(row):
    return row.welfare.mission_return


def resolve(bookings, services, earth_cases=(), *, record_complete=False):
    """Check ordinary programmes and preserve cancellations, attempts and adverse outcomes."""
    if len({row.booking_id for row in bookings}) != len(bookings):
        raise ValueError("Original bookings must have unique identifiers.")
    exposure_rows = [row for row in bookings if row.exposure() and row.evidence_date < END_OF_EVIDENCE]
    exposed = {(row.flight_id, row.dog_id) for row in exposure_rows}
    if any(not all(key) for key in exposed) or len(exposed) != len(exposure_rows):
        raise ValueError("Each actual exposure needs one assigned flight, dog and original booking.")
    open_exposures = [row for row in exposure_rows if row.welfare is None or
                      row.welfare.documented_welfare() == "unresolved"]
    releases = {(item.operator_id, item.ordinary_programme_id): item for item in services if item.is_released()}
    if len({(item.operator_id, item.ordinary_programme_id) for item in services}) != len(services):
        raise ValueError("Consolidate overlapping programme audits before resolution.")
    unresolved = defaultdict(list)
    by_service = defaultdict(list)
    for row in bookings:
        key = row.operator_id, row.ordinary_programme_id
        if row.evidence_date < END_OF_EVIDENCE and row.unresolved_severe_outcome:
            dates = row.welfare
            unresolved[key].append((dates.mission_return if dates else None) or row.exposure())
        if key in releases and row.accepted():
            by_service[key].append(row)
    qualified, tier10, dedicated, shared, patch, old_dog = set(), set(), set(), set(), set(), set()
    for key, rows in by_service.items():
        qualified_rows = list(matching_windows(rows, trip_date, flight_identity, unresolved.get(key, ())))
        if not qualified_rows:
            continue
        qualified.add(key)
        if max(n for _, n in qualified_rows) >= 10:
            tier10.add(key)
        if any(row.welfare.supported_with_patch() for cohort, _ in qualified_rows for row in cohort):
            patch.add(key)
        if any(row.old_dog_age_function_and_fitness_verified for cohort, _ in qualified_rows for row in cohort):
            old_dog.add(key)
        for style, names in (("separated", dedicated), ("shared_without_isolated_module", shared)):
            supported = [row for row in rows if row.isolation == style and row.welfare.supported_equipment()]
            if any(matching_windows(supported, trip_date, flight_identity, unresolved.get(key, ()))):
                names.add(key)

    earth_by_service = defaultdict(list)
    for row in earth_cases:
        if (all(row.operator_and_programme) and row.flight_id and row.individual_dog and row.customer_id
                and (row.flight_id, row.individual_dog) not in exposed and row.evidence_date < END_OF_EVIDENCE
                and row.comparable_occupied_orbit_verified and row.human_orbit_duration_hours >= 24
                and row.otherwise_eligible_dog_verified and row.trusted_earth_care_verified_with_before_and_after_welfare):
            earth_by_service[row.operator_and_programme].append(row)
    earth = {key for key, rows in earth_by_service.items() if any(
        matching_windows(rows, lambda row: row.human_flight_return,
                         lambda row: (row.flight_id, row.individual_dog, row.customer_id)))}
    counts = Counter(row.disposition for row in bookings)
    controls = {releases[key].independently_verified_operating_control_id for key in qualified} - {""}
    settled = record_complete and not unresolved and not open_exposures and len(releases) == len(services)
    core_status = "pass" if qualified else "not_met" if settled else "unresolved"
    return dict(core_status=core_status, core_programmes=sorted(qualified), two_operators=len(controls) >= 2,
                ten_or_more_flights=sorted(tier10), dedicated_programmes=sorted(dedicated),
                shared_cabin_programmes=sorted(shared), qualifying_patch_programmes=sorted(patch),
                qualifying_older_dog_programmes=sorted(old_dog), audited_booking_dispositions=dict(counts),
                distinct_exposed_animal_missions=len(exposed), distinct_exposed_flights=len({flight for flight, _ in exposed}),
                unresolved_severe_exposure_records=sum(len(issues) for issues in unresolved.values()),
                incomplete_or_unresolved_welfare_exposures=len(open_exposures),
                documented_adverse_candidate_exposures=sum(row.welfare.documented_welfare() == "not_met"
                                                          for row in exposure_rows if row.welfare),
                matched_earth_care_programmes=sorted(earth))
