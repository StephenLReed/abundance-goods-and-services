"""Evaluate anatomical and functional clinical endpoints and actual injury-level uptake."""

from dataclasses import dataclass

CLASSES = frozenset(("tibial_shaft","achilles"))
YEARS = (2035,2036)


@dataclass(frozen=True)
class DurationContrast:
    original_standard_median_days: float
    original_new_median_days: float
    one_sided_lower_relative_improvement: float

    def passes(self):
        return (self.original_standard_median_days>0
                and 0<self.original_new_median_days<=.80*self.original_standard_median_days
                and self.one_sided_lower_relative_improvement>0)


@dataclass(frozen=True)
class ClinicalEvidence:
    injury_class: str
    operator: str
    centers: tuple[str,...]
    original_participant_ids: frozenset[str]
    trial_predeclared_matched_and_independently_adjudicated: bool
    injury_origin_and_censoring_retained: bool
    serial_objective_max_spacing_days: float
    functional_two_successive_and_through_day_30: bool
    harm_observed_through_12_months: bool
    anatomical: DurationContrast
    functional: DurationContrast
    serious_excess_upper: float
    relevant_endpoint_upper_bounds: tuple[tuple[str,float],...]
    validated_workflow_version: str = "v1"
    independent_confirmatory_census: bool = False

    def passes(self, anatomical=True):
        harms=dict(self.relevant_endpoint_upper_bounds)
        relevant={"reoperation","reinjury"}
        if self.injury_class=="tibial_shaft":
            relevant.add("nonunion")
        return (self.injury_class in CLASSES and len(set(self.centers))>=2 and bool(self.original_participant_ids)
                and self.trial_predeclared_matched_and_independently_adjudicated and self.injury_origin_and_censoring_retained
                and self.functional_two_successive_and_through_day_30 and self.harm_observed_through_12_months
                and self.serious_excess_upper<=.02 and relevant<=harms.keys() and all(harms[k]<=.02 for k in relevant)
                and self.functional.passes() and (not anatomical or
                    (0<self.serial_objective_max_spacing_days<=14 and self.anatomical.passes())))


@dataclass(frozen=True)
class Uptake:
    injury_class: str
    year: int
    originally_eligible_injuries: int
    actual_unique_authorized_courses: int
    independent_claims_and_nonclaim_reconciliation: bool
    same_verified_intervention: bool = True

    def passes(self):
        return (self.injury_class in CLASSES and self.year in YEARS
                and 0<self.originally_eligible_injuries
                and .15*self.originally_eligible_injuries<=self.actual_unique_authorized_courses
                <=self.originally_eligible_injuries and self.independent_claims_and_nonclaim_reconciliation and self.same_verified_intervention)


def independent_clinical_gates(records, injury_class, anatomical=True):
    passing=[r for r in records if r.injury_class==injury_class and r.passes(anatomical)]
    return any(a.operator!=b.operator and a.validated_workflow_version==b.validated_workflow_version
               and a.original_participant_ids.isdisjoint(b.original_participant_ids)
               and not (a.independent_confirmatory_census and b.independent_confirmatory_census)
               for i,a in enumerate(passing) for b in passing[i+1:])


def national_class(uses,injury_class):
    relevant=[u for u in uses if u.injury_class==injury_class]
    return len(relevant)==2 and {u.year for u in relevant}==set(YEARS) and all(u.passes() for u in relevant)
