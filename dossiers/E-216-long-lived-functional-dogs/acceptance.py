"""Resolve age, mobility, activity, responsiveness, sensory performance and cohort outcomes."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import exp, fsum, lgamma, log, log1p

START = date(2035, 1, 1)
END = date(2036, 12, 31)
EVIDENCE_CUTOFF = date(2038, 9, 30)
DOMAINS = {"movement", "activity", "cognition_or_responsiveness", "sensation"}


def month_after(day, months):
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    first_next = date(y+(m==11), (m+1)%12+1, 1)
    return min(date(y, m+1, 1)+timedelta(days=day.day-1), first_next-timedelta(days=1))


def lower_binomial(successes, total, alpha=.05):
    """One-sided Clopper–Pearson lower limit counting incomplete records as failures."""
    if not (0 <= successes <= total and 0 < alpha < 1):
        raise ValueError("Invalid fixed denominator or confidence level.")
    if successes == 0:
        return 0.0
    constant = lgamma(total+1)
    terms = [(j, constant-lgamma(j+1)-lgamma(total-j+1)) for j in range(successes,total+1)]
    low, high = 0.0, successes/total
    for _ in range(46):
        p = (low+high)/2
        p_log, q_log = log(p), log1p(-p)
        tail = fsum(exp(base+j*p_log+(total-j)*q_log) for j,base in terms)
        if tail > alpha:
            high = p
        else:
            low = p
    return (low+high)/2


@dataclass(frozen=True)
class Identity:
    dog_id: str
    newest_plausible_birth: date
    earliest_identity_record: date
    evidence_date: date
    independently_verified_us_residency: bool
    credible_birth_or_conservative_lower_age: bool
    identity_and_chronology_reconciled: bool

    def admissible(self):
        return (bool(self.dog_id) and self.independently_verified_us_residency
                and self.credible_birth_or_conservative_lower_age and self.identity_and_chronology_reconciled
                and self.newest_plausible_birth <= self.earliest_identity_record <= month_after(self.newest_plausible_birth,24)
                and self.earliest_identity_record <= self.evidence_date <= EVIDENCE_CUTOFF)

    def age_at_least(self, years, day):
        return self.admissible() and month_after(self.newest_plausible_birth,years*12) <= day


@dataclass(frozen=True)
class Function:
    dog_id: str
    assessed_day: date
    evidence_date: date
    protocol_id: str
    percentiles: dict[str,float]
    independent_scoring_and_healthy_matched_3_to_5_reference: bool
    disabling_pain_or_disability_distorts_testing: bool
    protocol_frozen_on: date

    def interpretable(self):
        return (bool(self.protocol_id) and self.protocol_frozen_on <= min(self.assessed_day,date(2033,12,31))
                and self.assessed_day <= self.evidence_date <= EVIDENCE_CUTOFF
                and self.independent_scoring_and_healthy_matched_3_to_5_reference
                and not self.disabling_pain_or_disability_distorts_testing
                and self.percentiles.keys() == DOMAINS and all(0 <= p <= 100 for p in self.percentiles.values()))

    def young_function(self):
        return self.interpretable() and min(self.percentiles.values()) > 25


def function_pair(first, second):
    return (first is not None and second is not None and first.young_function() and second.young_function()
            and first.dog_id == second.dog_id and first.protocol_id == second.protocol_id
            and month_after(first.assessed_day,6) <= second.assessed_day <= month_after(first.assessed_day,12))


@dataclass(frozen=True)
class Individual:
    identity: Identity
    observed_alive: date
    independently_documented_alive: bool
    first: Function | None = None
    second: Function | None = None

    def extreme_survival(self, minimum_age):
        return (self.independently_documented_alive and START <= self.observed_alive <= END
                and self.observed_alive <= self.identity.evidence_date
                and self.identity.age_at_least(minimum_age,self.observed_alive))

    def retained_function(self, minimum_age=34):
        return (function_pair(self.first,self.second) and self.second.dog_id == self.identity.dog_id
                and START <= self.second.assessed_day <= END
                and self.second.assessed_day <= self.identity.evidence_date
                and self.identity.age_at_least(minimum_age,self.second.assessed_day))


@dataclass(frozen=True)
class Birth:
    dog_id: str
    full_birth_date: date
    original_identity_authenticated: bool
    survived_to_30_verified: bool = False
    independently_alive_or_possible_at_cutoff: bool = True
    pre_birthday: Function | None = None
    post_birthday: Function | None = None

    def remains_functional(self):
        birthday = month_after(self.full_birth_date,360)
        first, second = self.pre_birthday,self.post_birthday
        return (self.survived_to_30_verified and first is not None and second is not None
                and month_after(birthday,-6) <= first.assessed_day < birthday <= second.assessed_day
                and second.assessed_day <= min(END,birthday+timedelta(days=90))
                and first.dog_id == second.dog_id == self.dog_id
                and first.protocol_id == second.protocol_id and first.young_function() and second.young_function())


def cohort(births, *, representativeness_audited, all_original_eligible_births_preserved,
           binomial_reference_appropriate=False, design_adjusted_lower_bounds=None):
    if len({r.dog_id for r in births}) != len(births):
        raise ValueError("One verified original identity per birth-cohort record.")
    if any(r.survived_to_30_verified and not r.independently_alive_or_possible_at_cutoff for r in births):
        raise ValueError("A verified survivor cannot have died before the cutoff.")
    if not (representativeness_audited and all_original_eligible_births_preserved and len(births) >= 10000
            and all(r.dog_id and 2005 <= r.full_birth_date.year <= 2006 and r.original_identity_authenticated
                    for r in births)):
        return {"status":"unresolved_cohort_assembly"}
    verified = sum(r.survived_to_30_verified for r in births)
    functional = sum(r.remains_functional() for r in births)
    ceiling = sum(r.independently_alive_or_possible_at_cutoff for r in births)/len(births)
    lower_survival = lower_binomial(verified,len(births))
    lower_function = lower_binomial(functional,verified)
    if design_adjusted_lower_bounds is not None:
        adjusted_survival, adjusted_function = design_adjusted_lower_bounds
        if not all(0 <= bound <= 1 for bound in design_adjusted_lower_bounds):
            raise ValueError("Design-adjusted bounds must be valid probabilities.")
        lower_survival = min(adjusted_survival,lower_survival)
        lower_function = min(adjusted_function,lower_function)
    inferential_gate = binomial_reference_appropriate or design_adjusted_lower_bounds is not None
    return dict(status="assembled" if inferential_gate else "unresolved_sample_dependence",
                birth_denominator=len(births), verified_survivors=verified,
                cutoff_alive_or_possible_share_ceiling=ceiling, survival_lower95=lower_survival,
                functional_survivors=functional, function_lower95=lower_function,
                survival_pass=inferential_gate and lower_survival>.10,
                joint_pass=inferential_gate and lower_survival>.10 and lower_function>=.25)


@dataclass(frozen=True)
class ComparativeCohort:
    evidence_id: str
    independent_population_id: str
    eligible_representative_dogs_enrolled_age_eight_or_older: bool
    prospective_care_and_matching_verified: bool
    independent_adjudication_with_both_medians_observed: bool
    conservative_median_healthy_time_gain_years: float
    no_offsetting_serious_harm: bool
    assessed_through: date
    evidence_date: date

    def pass_evidence(self):
        return (bool(self.evidence_id) and bool(self.independent_population_id)
                and self.eligible_representative_dogs_enrolled_age_eight_or_older
                and self.prospective_care_and_matching_verified
                and self.independent_adjudication_with_both_medians_observed
                and self.conservative_median_healthy_time_gain_years >= 1
                and self.no_offsetting_serious_harm and self.assessed_through <= min(END,self.evidence_date)
                and self.evidence_date <= EVIDENCE_CUTOFF)


@dataclass(frozen=True)
class PaidCare:
    household_or_patient_id: str
    market_id: str
    date: date
    followup_and_appropriate_ordinary_service_verified: bool
    evidence_date: date


def moderate_healthspan(studies, ordinary_care):
    independent = {s.independent_population_id for s in studies if s.pass_evidence()}
    valid = [r for r in ordinary_care if r.household_or_patient_id and r.market_id and START <= r.date <= END
             and r.date <= r.evidence_date <= EVIDENCE_CUTOFF
             and r.followup_and_appropriate_ordinary_service_verified]
    by_year = {year: {r.household_or_patient_id for r in valid if r.date.year == year} for year in (2035,2036)}
    recurring = by_year[2035] & by_year[2036]
    market_sets = [{r.market_id for r in valid if r.date.year == year and r.household_or_patient_id in recurring}
                   for year in (2035,2036)]
    confirmed_markets = market_sets[0] & market_sets[1]
    return dict(independent_effective_cohorts=len(independent), effect_verified=len(independent)>=2,
                continuing_households=len(recurring), continuing_markets=len(confirmed_markets),
                ordinary_paid_extension=len(independent)>=2 and len(recurring)>=1000 and len(confirmed_markets)>=3)
