"""Evaluate weighted visual function and a separate clinically selected cohort."""

from dataclasses import dataclass
from math import sqrt

ONE_SIDED_95 = 1.6448536269514722


def lower(point, effective_n):
    if effective_n<=0 or not 0<=point<=1:
        return 0.0
    z=ONE_SIDED_95
    return (point+z*z/(2*effective_n)-z*sqrt((point*(1-point)+z*z/(4*effective_n))/effective_n))/(1+z*z/effective_n)


@dataclass(frozen=True)
class Population:
    total_weight: int
    fully_independent_weight: int
    spectacle_independent_weight: int
    ordinary_aid_weight: int
    effective_sample: float
    unmet_change_upper: float
    representative_all_states_dc_and_institutions: bool
    complete_tasks_and_access: bool
    verified_twelve_months_and_report_cutoff: bool
    child_and_subgroup_matched: bool = False
    lowest_group_independence: float = 0.0

    def valid(self):
        return (0<=self.fully_independent_weight<=self.spectacle_independent_weight<=self.total_weight
                and 0<=self.ordinary_aid_weight<=self.total_weight and self.total_weight>0 and self.effective_sample>0
                and self.representative_all_states_dc_and_institutions and self.complete_tasks_and_access
                and self.verified_twelve_months_and_report_cutoff and self.unmet_change_upper<=.02)

    def bound(self, track):
        if not self.valid():
            return 0.
        if track == "spectacle":
            qualifying = self.spectacle_independent_weight
        else:
            qualifying = self.fully_independent_weight
        return lower(qualifying/self.total_weight,self.effective_sample)

    def passes(self, track="adult"):
        if track=="universal":
            return (self.child_and_subgroup_matched and self.bound(track)>=.99
                    and self.lowest_group_independence>=.95)
        if track in {"adult","spectacle"}:
            return self.bound(track)>=.90
        raise ValueError("Unknown outcome")


@dataclass(frozen=True)
class Site:
    independent_site: str
    original_enrolled: int
    first_year_fully_independent: int


@dataclass(frozen=True)
class ClinicalProgram:
    sites: tuple[Site, ...]
    adjusted_lower: float
    matched_function_and_independent_followup: bool
    prespecified_complication_margin_met: bool
    unmatched_and_return_to_optics_counted_as_failures: bool

    def passes(self):
        return (len({s.independent_site for s in self.sites})>=10
                and all(0<=s.first_year_fully_independent<=s.original_enrolled for s in self.sites)
                and sum(s.original_enrolled for s in self.sites)>=10000
                and sum(s.first_year_fully_independent for s in self.sites)>.50*sum(s.original_enrolled for s in self.sites)
                and .50<self.adjusted_lower<=1
                and self.matched_function_and_independent_followup and self.prespecified_complication_margin_met
                and self.unmatched_and_return_to_optics_counted_as_failures)


def evaluate(adults, six_plus, clinical, formerly_regular_total, newly_independent, approved_matched_program):
    loc=clinical.passes()
    main=adults.passes()
    hybrid=(not main and adults.valid() and adults.ordinary_aid_weight>=.30*adults.total_weight
            and formerly_regular_total>0 and .05*formerly_regular_total<=newly_independent<=formerly_regular_total
            and approved_matched_program)
    return dict(adult_all_external=main,adult_all_external_lower=adults.bound("adult"),
                spectacle=adults.passes("spectacle"),spectacle_lower=adults.bound("spectacle"),
                six_plus=six_plus.passes("universal"),selected_clinical=loc,ordered_hybrid=hybrid)
