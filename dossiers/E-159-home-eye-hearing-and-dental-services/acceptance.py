"""Score dated, de-duplicated ordinary home-care evidence for three specialties."""

from dataclasses import dataclass
from datetime import date

SPECIALTIES=("eye","hearing","dental")
QUARTERS=(2,4)


@dataclass(frozen=True)
class Scope:
    version_and_indication: str
    specialty: str
    verified_lawful_ordinary_use: bool
    independent_prespecified_professional_reference_and_performance_qualified: bool
    open_referral_and_escalation: bool
    evaluated_fixture_with_matched_outcome: bool=False
    evaluated_machine_delivered_treatment_in_approved_home_scope: bool=False

    def passed(self):
        return (self.specialty in SPECIALTIES and self.verified_lawful_ordinary_use
                and self.independent_prespecified_professional_reference_and_performance_qualified and self.open_referral_and_escalation)


@dataclass(frozen=True)
class Episode:
    key: str
    resident: str
    household: str
    version_and_indication: str
    day: date
    verified_us_ordinary_paid_or_benefit_supported: bool
    reference_scope_and_home_acquisition_confirmed: bool
    independently_evaluated_machine_duty_completed: bool
    required_professional_interpretation_and_disposition_completed: bool
    matching_installed_fixture_actually_used: bool=False
    approved_treatment_actually_delivered_by_machine: bool=False
    ongoing_three_service_access_verified: bool=False

    def passed(self):
        return (self.day.year==2036 and self.verified_us_ordinary_paid_or_benefit_supported
                and self.reference_scope_and_home_acquisition_confirmed and self.independently_evaluated_machine_duty_completed
                and self.required_professional_interpretation_and_disposition_completed)


def score(episodes,scopes,*,eligible_populations=None,occupied_households=None,
          independently_matched_clinician_interpreted_home_capture=False,
          independently_matched_attended_care=False):
    approved={s.version_and_indication:s for s in scopes if s.passed()}
    if len({s.version_and_indication for s in scopes})!=len(scopes) or len({e.key for e in episodes})!=len(episodes):
        raise ValueError("Use one row per independent episode and approved design scope.")
    counts={(s,q):set() for s in SPECIALTIES for q in QUARTERS}
    fitted={key:set() for key in counts}
    treatment={key:set() for key in counts}
    sites={s:set() for s in SPECIALTIES}
    same_person={s:set() for s in SPECIALTIES}
    for e in episodes:
        scope=approved.get(e.version_and_indication)
        if scope is None or not e.passed():
            continue
        s=scope.specialty
        quarter=(e.day.month-1)//3+1
        if e.ongoing_three_service_access_verified:
            sites[s].add(e.household)
        same_person[s].add(e.resident)
        if quarter not in QUARTERS:
            continue
        key=(s,quarter)
        counts[key].add(e.resident)
        if scope.evaluated_fixture_with_matched_outcome and e.matching_installed_fixture_actually_used:
            fitted[key].add(e.resident)
        if scope.evaluated_machine_delivered_treatment_in_approved_home_scope and e.approved_treatment_actually_delivered_by_machine:
            treatment[key].add(e.resident)
    core={s:all(len(counts[s,q])>=10000 for q in QUARTERS) for s in SPECIALTIES}
    all_core=all(core.values())
    reach=bool(eligible_populations) and all(s in eligible_populations and eligible_populations[s]>0 and all(
          len(counts[s,q])<=eligible_populations[s]<=10*len(counts[s,q]) for q in QUARTERS) for s in SPECIALTIES)
    shared=set.intersection(*sites.values())
    household=bool(occupied_households) and occupied_households>0 and len(shared)<=occupied_households<=100*len(shared)
    fallback=not all_core and independently_matched_clinician_interpreted_home_capture
    return dict(**core,all_core=all_core,reach=all_core and reach,same_households=all_core and household,
                annual_verified_shared_households=len(shared),annual_same_person_count=len(set.intersection(*same_person.values())),
                fitted=all_core and all(len(x)>=10000 for x in fitted.values()),
                treatment=all_core and all(len(x)>=10000 for x in treatment.values()),
                ordered_clinician=bool(fallback),ordered_attended=not all_core and not fallback and independently_matched_attended_care)
