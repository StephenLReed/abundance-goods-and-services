"""Score original observed wet-room and garment duty cohorts."""

from dataclasses import dataclass
from datetime import date

CLASSES=("soap","shampoo")


@dataclass(frozen=True)
class Job:
    key: str
    day: date
    in_scope_with_active_assent: bool
    timely_first_accepted: bool
    independently_verified_physical_completion: bool
    rescue_or_routine_manual_machine_guidance: bool
    cleanser: str | None=None
    correct_article_and_portion_first: bool=False
    actual_water_profile_start_preset_and_stop: bool=False
    lower_garment_and_all_fit_and_closures_physical: bool=False

    def passed(self):
        return (self.in_scope_with_active_assent and self.timely_first_accepted
                and self.independently_verified_physical_completion and not self.rescue_or_routine_manual_machine_guidance)


@dataclass(frozen=True)
class Site:
    home: str
    offering: str
    family: str
    original_schedule: frozenset[str]
    jobs: tuple[Job,...]
    independent_paid_occupied_us_home_commissioning_and_consent: bool
    authorized_independent_local_shutdown_loss_modes_and_safe_restoration: bool
    verified_scoped_release_comfort_and_incident_evidence: bool
    wet_noncommands: int=0
    unintended_discharges: int=0
    independent_ambient_heating_with_safe_shutdown: bool=False

    def __post_init__(self):
        if len(self.jobs)!=len(self.original_schedule) or {j.key for j in self.jobs}!=self.original_schedule:
            raise ValueError("Retain all original first opportunities, including aborts and refusals.")

    def passed(self,start,extension=False):
        if (not self.independent_paid_occupied_us_home_commissioning_and_consent
                or not self.authorized_independent_local_shutdown_loss_modes_and_safe_restoration
                or not self.verified_scoped_release_comfort_and_incident_evidence or len(self.jobs)<20):
            return False
        finished=[j for j in self.jobs if j.passed()]
        if self.family=="shower":
            if extension and not self.independent_ambient_heating_with_safe_shutdown:
                return False
            if self.wet_noncommands<100 or not 0<=100*self.unintended_discharges<=2*self.wet_noncommands:
                return False
            for label in CLASSES:
                requests=[j for j in self.jobs if j.cleanser==label]
                correct=sum(j.in_scope_with_active_assent and j.correct_article_and_portion_first for j in requests)
                if len(requests)<10 or 10*correct<9*len(requests):
                    return False
            finished=[j for j in finished if j.cleanser in CLASSES and j.correct_article_and_portion_first
                      and j.actual_water_profile_start_preset_and_stop]
        elif self.family=="dressing":
            if extension:
                finished=[j for j in finished if j.lower_garment_and_all_fit_and_closures_physical]
        else:
            return False
        return 10*len(finished)>=9*len(self.jobs) and {(j.day-start).days//30 for j in finished}=={0,1,2}


def score(start, sites, *, independently_matched_accessible_alternative=False,
          independently_matched_ordinary_bath_and_staff=False):
    if start.year!=2036 or (date(2036,12,31)-start).days<89 or any(
            not 0<=(j.day-start).days<90 for s in sites for j in s.jobs):
        raise ValueError("Use a common original 90-day window wholly within 2036.")
    keys={(s.home,s.offering,s.family) for s in sites}
    if len(keys)!=len(sites):
        raise ValueError("Supply each original home, offering and family only once.")

    def group(family,extension=False):
        return [s for s in sites if s.family==family and s.passed(start,extension)]

    def valid(rows):
        return len({s.home for s in rows})>=5 and len({s.offering for s in rows})>=2

    shower,dressing=group("shower"),group("dressing")
    both=valid(shower) and valid(dressing)
    shared={s.home for s in shower}&{s.home for s in dressing}
    same=both and all(valid([s for s in rows if s.home in shared]) for rows in (shower,dressing))
    matched=not both and independently_matched_accessible_alternative
    return dict(shower=valid(shower),dressing=valid(dressing),both=both,same_homes=same,
                whole_outfit=valid(group("dressing",True)),heated=valid(group("shower",True)),
                ordered_accessible=matched,ordered_conventional=not both and not matched and independently_matched_ordinary_bath_and_staff)
