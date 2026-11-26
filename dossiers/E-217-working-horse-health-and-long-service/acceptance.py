"""E-217 acceptance for an original horse and rider's documented return."""

from dataclasses import dataclass
from datetime import date, timedelta
import importlib.util
from pathlib import Path
import sys


WINDOW_START=date(2035,1,1)
WINDOW_END=date(2036,12,31)
REVIEW_CUTOFF=date(2038,9,30)


def anniversary(day, months):
    year, index=divmod(day.year*12+day.month-1+months,12)
    after=date(year+(index==11),(index+1)%12+1,1)
    return min(date(year,index+1,1)+timedelta(days=day.day-1),after-timedelta(days=1))


@dataclass(frozen=True)
class Identity:
    horse_id: str
    latest_plausible_birth: date
    original_breed_registry_or_veterinary_identity_verified: bool
    independent_us_lifetime_continuity_verified: bool


@dataclass(frozen=True)
class Workday:
    horse_id: str
    rider_id: str
    ranch_id: str
    day: date
    evidence_date: date
    independent_useful_mounted_work_verified: bool
    veterinary_welfare_and_rider_safety_verified: bool
    independent_terminal_observation: bool = False
    paid_assignment_verified: bool = False

    def qualifies(self):
        return (bool(self.horse_id and self.rider_id and self.ranch_id) and self.day<=self.evidence_date<=REVIEW_CUTOFF
                and self.independent_useful_mounted_work_verified and self.veterinary_welfare_and_rider_safety_verified)


@dataclass(frozen=True)
class Service:
    horse: Identity
    original_useful_work: Workday
    first_observation_date: date
    last_observation_date: date
    all_documented_days: tuple[Workday,...]
    original_pair_beginning_independently_authenticated: bool
    living_observation: date | None = None
    living_age_independently_verified: bool = False
    second_generation_rider_id: str = ""
    second_generation_work_start: date | None = None
    second_adult_generation_and_start_independently_verified: bool = False

    def resolve(self, *, cohort_entry=False):
        old=self.horse
        initial=self.original_useful_work
        start=self.first_observation_date
        end=self.last_observation_date
        identity_ok=(bool(old.horse_id) and old.original_breed_registry_or_veterinary_identity_verified
                     and old.independent_us_lifetime_continuity_verified)
        age34=(identity_ok and self.living_age_independently_verified and self.living_observation is not None
               and WINDOW_START<=self.living_observation<=WINDOW_END
               and anniversary(old.latest_plausible_birth,34*12)<=self.living_observation)
        allowed_window=WINDOW_START<=start<=end<=WINDOW_END and anniversary(start,6)<=end<=anniversary(start,12)
        verified=[d for d in self.all_documented_days if d.horse_id==old.horse_id and d.qualifies()]
        pair=[d for d in verified if d.rider_id==initial.rider_id and start<=d.day<=end]
        last=max((d.day for d in pair),default=date.min)
        pair_days=len({d.day for d in pair})
        long_enough=anniversary(initial.day,360)<=last
        initial_ok=(identity_ok and initial.horse_id==old.horse_id and initial.qualifies()
                    and self.original_pair_beginning_independently_authenticated
                    and anniversary(old.latest_plausible_birth,48)<=initial.day)
        core=all((allowed_window,initial_ok,pair_days>=12,long_enough,
                  any(d.day==last and d.independent_terminal_observation for d in pair)))
        seasons=set()
        if core:
            terminal_year=last.year
            historical_eligible=[d for d in verified if terminal_year-31<=d.day.year<=terminal_year and d.day<=last
                                 and (not cohort_entry or d.day>=initial.day)]
            by_season={y:{d.day for d in historical_eligible if d.day.year==y}
                       for y in range(terminal_year-31,terminal_year+1)}
            seasons={year for year,days in by_season.items() if len(days)>=12}
        second_start=self.second_generation_work_start
        secondary_rider=self.second_generation_rider_id
        generation=(core and self.second_adult_generation_and_start_independently_verified
                    and bool(secondary_rider) and secondary_rider!=initial.rider_id and second_start is not None
                    and anniversary(initial.day,240)<=second_start
                    and any(d.rider_id==secondary_rider and max(start,second_start)<=d.day<=end for d in verified))
        paid_counts={y:len({d.day for d in verified if d.day.year==y and d.rider_id==initial.rider_id
                            and d.paid_assignment_verified}) for y in (2035,2036)}
        return dict(age34_living=age34, original_pair_after30=core, final_pair_days=pair_days,
                    qualifying_seasons=sorted(seasons), thirty_in32=core and last.year in seasons and len(seasons)>=30,
                    thirty_consecutive=core and all(y in seasons for y in range(last.year-29,last.year+1)),
                    second_adult_generation=generation, paid_extension=core and min(paid_counts.values())>=12)


@dataclass(frozen=True)
class Successor:
    original_useful_work: Workday
    alternate_horse_id: str
    start: date
    end: date
    verified_successor_days: tuple[Workday,...]
    retirement_and_original_horse_continuity_verified: bool
    independent_same_work_profile_and_welfare: bool

    def passes(self):
        original=self.original_useful_work
        if not (original.qualifies() and self.alternate_horse_id and self.alternate_horse_id!=original.horse_id
                and WINDOW_START<=self.start<=self.end<=WINDOW_END
                and anniversary(self.start,6)<=self.end<=anniversary(self.start,12)
                and self.retirement_and_original_horse_continuity_verified
                and self.independent_same_work_profile_and_welfare):
            return False
        days=[d for d in self.verified_successor_days if d.qualifies() and self.start<=d.day<=self.end
              and (d.horse_id,d.rider_id,d.ranch_id)==(self.alternate_horse_id,original.rider_id,original.ranch_id)]
        return (len({d.day for d in days})>=12
                and any(d.independent_terminal_observation and anniversary(original.day,360)<=d.day for d in days))


def lower_bound(success,total):
    """Reuse the independently checked exact reference from E-216."""
    path = Path(__file__).resolve().parent.parent/"E-216-long-lived-functional-dogs"/"acceptance.py"
    name = "e216_equine_statistical_reference"
    spec = importlib.util.spec_from_file_location(name,path)
    reference = importlib.util.module_from_spec(spec)
    sys.modules[name] = reference
    spec.loader.exec_module(reference)
    return reference.lower_binomial(success,total)


@dataclass(frozen=True)
class Entrant:
    independently_verified_pair_id: str
    horse_id: str
    rider_id: str
    initial_year: int
    has_not_been_ruled_out_by_survival_work_or_identity: bool
    history: Service | None = None


def cohort(records, *, current_original_sample_audited, frame_frozen_by_end_2030,
           independent_binomial_appropriate=False, design_adjusted_lower_if_needed=None):
    ids=[r.independently_verified_pair_id for r in records]
    pair=[(r.horse_id,r.rider_id) for r in records]
    if len(set(ids))!=len(records) or len(set(pair))!=len(records):
        raise ValueError("An original horse-rider pair is counted once.")
    n=len(records)
    if not (n>=1000 and current_original_sample_audited and frame_frozen_by_end_2030
            and all(r.independently_verified_pair_id and r.horse_id and r.rider_id and 2005<=r.initial_year<=2006
                    for r in records)):
        return {"status":"unresolved_original_frame"}
    ceiling=sum(r.has_not_been_ruled_out_by_survival_work_or_identity for r in records)/n
    qualified=0
    used_horses=set()
    for r in records:
        s=r.history
        if s is None:
            continue
        observed=(s.horse.horse_id,s.original_useful_work.rider_id,s.original_useful_work.day.year)
        if observed!=(r.horse_id,r.rider_id,r.initial_year):
            raise ValueError("Historical record is inconsistent with the original entrant.")
        if s.resolve(cohort_entry=True)["thirty_in32"]:
            if not r.has_not_been_ruled_out_by_survival_work_or_identity or r.horse_id in used_horses:
                raise ValueError("A confirmed pass cannot be impossible or reuse a horse credited to another pair.")
            used_horses.add(r.horse_id)
            qualified+=1
    bound=lower_bound(qualified,n)
    if design_adjusted_lower_if_needed is not None:
        if not 0<=design_adjusted_lower_if_needed<=1:
            raise ValueError("The design-adjusted lower bound must be a probability.")
        bound=min(bound,design_adjusted_lower_if_needed)
    inferential_gate=independent_binomial_appropriate or design_adjusted_lower_if_needed is not None
    return dict(status="ruled_out" if ceiling<.05 else "adjudicated" if inferential_gate else "unresolved_design_bound",
                original_pairs=n, verified_passes=qualified, upper_possible_share=ceiling,
                lower_95=bound, meets_cohort_gate=inferential_gate and bound>=.05)


def national_comparator(pair_pass, successor_pass, *, national_search_resolved=False):
    if pair_pass:
        return "original_pair"
    if national_search_resolved:
        return "matched_successor" if successor_pass else "neither_verified"
    return "unresolved"
