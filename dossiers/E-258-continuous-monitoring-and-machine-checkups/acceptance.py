"""Verify original periods and actual physical home examinations."""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Signal:
    """Declared per-day sample opportunities with independent usable counts."""

    called_days: tuple[tuple[date, int], ...]
    accepted: tuple[tuple[date, int], ...]
    reference_validated: bool
    improves_prespecified_decision: bool
    clock_and_cadence_justified: bool

    def qualifies(self, start, within_day, days_in_scope):
        expected, observed = dict(self.called_days), dict(self.accepted)
        if (not self.reference_validated or not self.improves_prespecified_decision
                or not self.clock_and_cadence_justified or not expected
                or len(expected)!=len(self.called_days) or len(observed)!=len(self.accepted)
                or not set(observed)<=set(expected)):
            return False
        if any(not (start<=day<start+timedelta(days=180) and 0<=observed.get(day,0)<=n and n>0)
               for day,n in expected.items()):
            return False
        passed=sum(observed.get(day,0)>=n*within_day for day,n in expected.items())
        return passed>=len(expected)*days_in_scope


@dataclass(frozen=True)
class Resident:
    home_id: str
    participant_id: str
    primary: Signal
    secondary: Signal
    paid_occupied_us: bool = True
    shared_clinical_window_verified: bool = True
    literal_lower_leg_patch_validated: bool = False

    def qualifies(self, start):
        return (self.paid_occupied_us and self.shared_clinical_window_verified
                and self.primary.qualifies(start,.80,.90)
                and self.secondary.qualifies(start,.70,.80))


@dataclass(frozen=True)
class Exam:
    event_id: str
    participant_id: str
    observed_date: date
    clinical_physical_measurement: bool
    reference_agreement: bool
    useful_timely_lawful_initial_disposition: bool
    outside_needed: bool = False
    appropriate_provider_accepted_in_clock: bool = False
    actual_rail_instrument_contact_or_imaging: bool = False
    downstream_completed: bool = False

    def qualifies(self, start):
        return (start<=self.observed_date<start+timedelta(days=180)
                and self.clinical_physical_measurement and self.reference_agreement
                and self.useful_timely_lawful_initial_disposition)


@dataclass(frozen=True)
class Offering:
    operator: str
    residents: tuple[Resident, ...]
    exams: tuple[Exam, ...]
    prospective_metrics: dict
    independently_validated_uses_and_versions: bool
    clinician_available: bool
    original_schedules_complete: bool

    def qualifies(self, start):
        m=self.prospective_metrics
        if (not self.independently_validated_uses_and_versions or not self.clinician_available
                or not self.original_schedules_complete or len(self.exams)<20
                or len({e.event_id for e in self.exams})!=len(self.exams)
                or any(not start<=e.observed_date<start+timedelta(days=180) for e in self.exams)):
            return False
        if not (m["sensitivity"]>=.85 and m["specificity"]>=.80
                and m["sensitivity_lower"]>=.75 and m["specificity_lower"]>=.70):
            return False
        needed=tuple(e for e in self.exams if e.outside_needed)
        return (sum(e.qualifies(start) for e in self.exams)>=.90*len(self.exams)
                and sum(e.appropriate_provider_accepted_in_clock for e in needed)>=.90*len(needed))

    def homes(self, start, scope):
        if not self.qualifies(start):
            return ()
        result=[]
        for subject in self.residents:
            if not subject.qualifies(start) or (scope!="core" and not subject.literal_lower_leg_patch_validated):
                continue
            dates=sorted(e.observed_date for e in self.exams
                         if e.participant_id==subject.participant_id and e.qualifies(start)
                         and (scope!="rail" or e.actual_rail_instrument_contact_or_imaging))
            if dates and (dates[-1]-dates[0]).days>=30:
                result.append(subject.home_id)
        return tuple(result)


def cohort(offerings, start, scope="core"):
    if scope not in {"core","patch","rail"}:
        raise ValueError("Unrecognized verification scope")
    if start.year!=2036 or (start+timedelta(days=179)).year!=2036:
        return ()
    homes=[r.home_id for p in offerings for r in p.residents]
    people=[r.participant_id for p in offerings for r in p.residents]
    if len(homes)!=len(set(homes)) or len(people)!=len(set(people)):
        return ()
    rows=tuple((offer.operator,home) for offer in offerings for home in offer.homes(start,scope))
    return rows if len(rows)>=5 and len({provider for provider,home in rows})>=2 else ()
