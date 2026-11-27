"""Score original cleaning jobs, verified surfaces and active labor displacement."""

from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass(frozen=True)
class Job:
    key: str
    day: date
    independent_timely_clean_finish_and_safety_verified: bool
    frozen_eligible_area_accepted: float
    routine_takeover: bool
    night_quiet_within_resident_scope: bool=False


@dataclass(frozen=True)
class Transfer:
    original_run: str
    actual_distinct_eligible_panes_cleaned: int
    independent_verified_safe_machine_transition_without_hand_reposition: bool


@dataclass(frozen=True)
class Site:
    home: str
    offering: str
    family: str
    original_job_ids: frozenset[str]
    jobs: tuple[Job,...]
    independent_paid_us_occupied_commissioned: bool
    fixed_lighting_or_night_and_original_surface_measurement_verified: bool
    unresolved_severe_safety_event: bool
    independent_matched_first_and_repeat_manual_comparator: bool
    manual_active_minutes: float
    machine_active_human_minutes: float
    ordinary_work_received_no_routine_operational_help: bool=False
    transfers: tuple[Transfer,...]=()
    approved_elevated_scope_control_and_recovery_verified: bool=False

    def __post_init__(self):
        if len(self.jobs)!=len(self.original_job_ids) or {x.key for x in self.jobs}!=self.original_job_ids:
            raise ValueError("Keep each original job including safety refusal, missing work and rescue.")
        if len({r.original_run for r in self.transfers})!=len(self.transfers):
            raise ValueError("Count a varied multi-pane run only once.")

    def passed(self,start):
        if (self.family not in ("floor","pane","elevated") or not self.independent_paid_us_occupied_commissioned
                or not self.fixed_lighting_or_night_and_original_surface_measurement_verified
                or self.unresolved_severe_safety_event):
            return False
        floor=self.family=="floor"
        if self.family=="elevated" and not self.approved_elevated_scope_control_and_recovery_verified:
            return False
        if len(self.jobs)<(30 if floor else 20) or not floor and len({j.day for j in self.jobs})<4:
            return False
        accepted=[j for j in self.jobs if j.independent_timely_clean_finish_and_safety_verified
                  and .90<=j.frozen_eligible_area_accepted<=1
                  and not j.routine_takeover and (not floor or j.night_quiet_within_resident_scope)]
        return 10*len(accepted)>=9*len(self.jobs) and {(j.day-start).days//30 for j in accepted}=={0,1,2}

    def displacement(self):
        return (self.independent_matched_first_and_repeat_manual_comparator and isfinite(self.manual_active_minutes)
                and 0<=2*self.machine_active_human_minutes<=self.manual_active_minutes and self.manual_active_minutes>0)

    def transfer(self):
        return sum(r.actual_distinct_eligible_panes_cleaned>=2 and
                   r.independent_verified_safe_machine_transition_without_hand_reposition for r in self.transfers)>=4


def score(start,sites, *, independently_matched_mixed_devices_and_staff=False, independently_matched_conventional_staff=False):
    if start.year!=2036 or (date(2036,12,31)-start).days<89 or any(
            not 0<=(j.day-start).days<90 for s in sites for j in s.jobs):
        raise ValueError("Use the original shared 90-day window wholly within 2036.")
    if len({(s.home,s.offering,s.family) for s in sites})!=len(sites):
        raise ValueError("Count a household-offering-family once.")
    earned={family:[s for s in sites if s.family==family and s.passed(start)] for family in ("floor","pane","elevated")}

    def valid(rows):
        return len({s.home for s in rows})>=5 and len({s.offering for s in rows})>=2

    def paired(rows_one,rows_two):
        common={s.home for s in rows_one}&{s.home for s in rows_two}
        return all(valid([s for s in rows if s.home in common]) for rows in (rows_one,rows_two))

    floor,pane=earned["floor"],earned["pane"]
    floor_labor,pane_labor=([s for s in cohort if s.displacement()] for cohort in (floor,pane))
    both_labor=valid(floor_labor) and valid(pane_labor)
    same=paired(floor_labor,pane_labor)
    floor_strict=[s for s in floor_labor if s.ordinary_work_received_no_routine_operational_help]
    pane_strict=[s for s in pane_labor if s.ordinary_work_received_no_routine_operational_help]
    strict=paired(floor_strict,pane_strict)
    mixed=not both_labor and independently_matched_mixed_devices_and_staff
    return dict(floor=valid(floor),pane=valid(pane),both_basic=valid(floor) and valid(pane),displacement=both_labor,
                same_home_displacement=same,no_routine_help=strict,transfer=valid([s for s in pane if s.transfer()]),
                elevated=valid(earned["elevated"]),ordered_mixed=mixed,
                ordered_staffed=not both_labor and not mixed and independently_matched_conventional_staff)
