"""Verify original periods and actual physical home examinations."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import sqrt


def lower95(hits, count):
    if count <= 0:
        return 0
    z = 1.959963984540054
    rate = hits / count
    return (rate+z*z/(2*count)-z*sqrt((rate*(1-rate)+z*z/(4*count))/count))/(1+z*z/count)


@dataclass(frozen=True)
class DiagnosticEvidence:
    """Each tuple counts positive first disposition, negative and unresolved."""

    reference_positive: tuple[int, int, int]
    reference_negative: tuple[int, int, int]
    missing_reference: tuple[int, int, int]
    independent_prospective_and_masked: bool
    threshold_and_population_declared: bool

    def metrics(self):
        if any(v < 0 for row in (self.reference_positive, self.reference_negative, self.missing_reference) for v in row):
            raise ValueError("Negative encounter count")
        positive = sum(self.reference_positive)+sum(self.missing_reference[1:])
        negative = sum(self.reference_negative)+self.missing_reference[0]+self.missing_reference[2]
        accepted_positive = self.reference_positive[0]
        accepted_negative = self.reference_negative[1]
        return dict(sensitivity=accepted_positive/positive if positive else 0,
                    specificity=accepted_negative/negative if negative else 0,
                    sensitivity_lower=lower95(accepted_positive,positive),
                    specificity_lower=lower95(accepted_negative,negative))

    def qualifies(self, scope):
        m = self.metrics()
        thresholds = (.85,.80,.75,.70) if scope == "core" else (.90,.75,.80,.65)
        return (self.independent_prospective_and_masked and self.threshold_and_population_declared
                and all(score >= bar for score,bar in zip(m.values(),thresholds)))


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
    evidence: DiagnosticEvidence
    independently_validated_uses_and_versions: bool
    clinician_available: bool
    original_schedules_complete: bool
    machine_initial_disposition: bool = True

    def qualifies(self, start):
        if (not self.independently_validated_uses_and_versions or not self.clinician_available
                or not self.original_schedules_complete or len(self.exams)<20
                or len({e.event_id for e in self.exams})!=len(self.exams)
                or any(not start<=e.observed_date<start+timedelta(days=180) for e in self.exams)):
            return False
        if not self.evidence.qualifies("core"):
            return False
        needed=tuple(e for e in self.exams if e.outside_needed)
        return (sum(e.qualifies(start) for e in self.exams)>=.90*len(self.exams)
                and sum(e.appropriate_provider_accepted_in_clock for e in needed)>=.90*len(needed))

    def homes(self, start, scope):
        if not self.qualifies(start) or self.machine_initial_disposition == (scope == "clinician"):
            return ()
        result=[]
        for subject in self.residents:
            if not subject.qualifies(start) or (scope in {"patch","rail"} and not subject.literal_lower_leg_patch_validated):
                continue
            dates=sorted(e.observed_date for e in self.exams
                         if e.participant_id==subject.participant_id and e.qualifies(start)
                         and (scope!="rail" or e.actual_rail_instrument_contact_or_imaging))
            if dates and (dates[-1]-dates[0]).days>=30:
                result.append(subject.home_id)
        return tuple(result)


def cohort(offerings, start, scope="core"):
    if scope not in {"core","patch","rail","clinician"}:
        raise ValueError("Unrecognized verification scope")
    if start.year!=2036 or (start+timedelta(days=179)).year!=2036:
        return ()
    homes=[r.home_id for p in offerings for r in p.residents]
    people=[r.participant_id for p in offerings for r in p.residents]
    if len(homes)!=len(set(homes)) or len(people)!=len(set(people)):
        return ()
    rows=tuple((offer.operator,home) for offer in offerings for home in offer.homes(start,scope))
    return rows if len(rows)>=5 and len({provider for provider,home in rows})>=2 else ()


@dataclass(frozen=True)
class Assay:
    event_id: str
    person: str
    collected: date
    initiated_at_home: bool
    original_valid: bool
    independently_verified_custody_and_safety: bool
    days_to_value: int
    assay_onsite: bool = False
    sample_machine_collected: bool = False

    def passes(self, scope):
        return (self.initiated_at_home and self.original_valid and self.independently_verified_custody_and_safety
                and 0<=self.days_to_value<=7 and (scope == "collected" or self.assay_onsite)
                and (scope != "automated" or self.sample_machine_collected))


@dataclass(frozen=True)
class Skin:
    event_id: str
    person: str
    examined: date
    baseline_first_in_scope: bool
    reference_verified: bool
    needed_action_or_handoff_done: bool
    independently_verified_image_and_disposition: bool

    def passes(self):
        return (self.baseline_first_in_scope and self.reference_verified
                and self.needed_action_or_handoff_done and self.independently_verified_image_and_disposition)


@dataclass(frozen=True)
class Modules:
    assays: tuple[Assay, ...]
    assay_analytical_good: int
    assay_analytical_original: int
    assay_independently_validated: bool
    skin: tuple[Skin, ...]
    skin_validation: DiagnosticEvidence

    def blood_people(self, start, scope):
        if not (self.assay_independently_validated
                and 0 < self.assay_analytical_original
                and .90*self.assay_analytical_original <= self.assay_analytical_good <= self.assay_analytical_original):
            return set()
        end = start+timedelta(days=180)
        original = tuple(e for e in self.assays if start<=e.collected<end)
        if not original or len({e.event_id for e in original})!=len(original):
            return set()
        valid=tuple(e for e in original if e.passes(scope))
        if len(valid)<.90*len(original):
            return set()
        result=set()
        for person in {e.person for e in valid}:
            dates=sorted(e.collected for e in valid if e.person==person)
            if (dates[-1]-dates[0]).days>=30:
                result.add(person)
        return result

    def skin_people(self, start):
        if (not self.skin_validation.qualifies("skin")
                or len({e.event_id for e in self.skin})!=len(self.skin)):
            return set()
        return {e.person for e in self.skin if start<=e.examined<start+timedelta(days=180) and e.passes()}


def same_cohort_modules(offerings, modules, start, tracks, core_scope="core"):
    """Score conjunctive modules only in independently eligible original residents."""
    admissible=dict()
    for provider,registrations in zip(offerings,modules,strict=True):
        eligible=set(registrations.skin_people(start)) if "skin" in tracks else {r.participant_id for r in provider.residents}
        for scope in ("collected","onsite","automated"):
            if scope in tracks:
                eligible &= registrations.blood_people(start,scope)
        for person in provider.residents:
            admissible[provider.operator,person.home_id] = person.participant_id in eligible
    result=tuple((provider,home) for provider,home in cohort(offerings,start,core_scope)
                 if admissible[provider,home])
    return result if len(result)>=5 and len({p for p,h in result})>=2 else ()
