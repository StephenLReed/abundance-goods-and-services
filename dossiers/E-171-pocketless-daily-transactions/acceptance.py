"""Resolve independently audited ordinary outing cohorts and weighted survey gates."""

from dataclasses import dataclass
from datetime import date
from math import isclose, isfinite
from statistics import fmean

QUARTERS=(2,4)
CONVENTIONAL=frozenset(("phone","billfold","payment_card","id_card","key","access_fob"))
OBJECTS=CONVENTIONAL | {"loose_cash","wearable","other"}


@dataclass(frozen=True)
class Day:
    day: date
    carried: frozenset[str]
    original_intended_tasks_completed_as_logged: bool
    actually_used_loose_cash: bool=False
    retrieved_conventional_object: bool=False
    robot_carried_backup_for_original_outing: bool=False

    def __post_init__(self):
        if not self.carried<=OBJECTS:
            raise ValueError("Classify every carried device or prohibited object.")

    def qualifies(self,mode):
        if not self.original_intended_tasks_completed_as_logged:
            return False
        if self.actually_used_loose_cash or self.carried & CONVENTIONAL:
            return False
        if mode=="robot":
            return self.robot_carried_backup_for_original_outing
        if self.retrieved_conventional_object:
            return False
        return mode=="ordinary" or not self.carried & {"wearable","other"}


@dataclass(frozen=True)
class Adult:
    key: str
    eligible_thirty_ordinary_outings: bool
    original_first_thirty: tuple[date,...]
    days: tuple[Day,...]
    final_adjusted_weight: float
    independently_verified_first_cohort: bool

    def __post_init__(self):
        if self.final_adjusted_weight<=0 or not isfinite(self.final_adjusted_weight):
            raise ValueError("Use a positive final survey weight.")
        original=self.original_first_thirty
        actual=tuple(d.day for d in self.days)
        if tuple(sorted(set(original)))!=original or len(set(actual))!=len(actual) or not set(actual)<=set(original):
            raise ValueError("Use dated original first days, retaining missing original observations.")

    def qualifies(self,mode):
        return (self.eligible_thirty_ordinary_outings and self.independently_verified_first_cohort
                and len(self.original_first_thirty)==30 and sum(d.qualifies(mode) for d in self.days)>=27)


@dataclass(frozen=True)
class Quarter:
    year: int
    quarter: int
    region: str
    probability_recruited_before_quarter_and_strata_independently_validated: bool
    audited_coverage_nonresponse_and_missing_sensitivity_verified: bool
    enrolled: tuple[Adult,...]
    ordinary_ci_lower95: float
    ambient_ci_lower95: float
    regional_minimum_sample_in_registered_design: int=2500

    def __post_init__(self):
        if len({a.key for a in self.enrolled})!=len(self.enrolled) or any(
                (d.year,(d.month-1)//3+1)!=(self.year,self.quarter)
                for a in self.enrolled for d in a.original_first_thirty):
            raise ValueError("Retain distinct eligible adults and their original scoped days.")

    def estimate(self,mode):
        eligible=[a for a in self.enrolled if a.eligible_thirty_ordinary_outings]
        if not eligible:
            return 0,0.0
        total=fmean(a.final_adjusted_weight for a in eligible)
        achieved=fmean(a.final_adjusted_weight*a.qualifies(mode) for a in eligible)
        return len(eligible),achieved/total

    def qualifies(self,mode,threshold):
        n,estimate=self.estimate(mode)
        lower=self.ordinary_ci_lower95 if mode=="ordinary" else self.ambient_ci_lower95
        minimum=2500 if self.region=="US" else self.regional_minimum_sample_in_registered_design
        return (self.year==2036 and self.quarter in QUARTERS and n>=minimum>0
                and self.probability_recruited_before_quarter_and_strata_independently_validated
                and self.audited_coverage_nonresponse_and_missing_sensitivity_verified
                and lower>=threshold and (lower<=estimate or isclose(lower,estimate)))


@dataclass(frozen=True)
class RobotHome:
    household: str
    state: str
    quarter: int
    independent_paid_operating_arrangement_verified: bool
    adult: Adult

    def qualifies(self):
        return (self.independent_paid_operating_arrangement_verified and self.quarter in QUARTERS
                and {(d.year,(d.month-1)//3+1) for d in self.adult.original_first_thirty}=={(2036,self.quarter)}
                and self.adult.qualifies("robot"))


def score(samples,robot_homes=(), *, preregistered_metros=()):
    cohort={(x.region,x.quarter):x for x in samples}
    if len(cohort)!=len(samples):
        raise ValueError("Use a single independently registered sample per geography and quarter.")

    def repeated(region,mode,threshold):
        return all((region,q) in cohort and cohort[region,q].qualifies(mode,threshold) for q in QUARTERS)

    robot={q:{(r.household,r.state,r.adult.key) for r in robot_homes if r.quarter==q and r.qualifies()} for q in QUARTERS}
    consistent=set.intersection(*robot.values())
    regional=(len(set(preregistered_metros))==len(preregistered_metros)==2 and "US" not in preregistered_metros
              and all(repeated(m,"ordinary",.25) for m in preregistered_metros))
    return dict(national=repeated("US","ordinary",.25),majority=repeated("US","ordinary",.50),
                ambient=repeated("US","ambient",.25),regional=regional,
                robot=len({home for home,state,adult in consistent})>=5 and len({state for home,state,adult in consistent})>=2)
