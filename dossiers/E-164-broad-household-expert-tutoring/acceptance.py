"""Score real instruction, original home learners and delayed unaided transfer."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import product

DOMAINS={"math","literacy","science","music"}
BANDS={"4-5","6-8","9-12"}
QUARTERS={2,4}


@dataclass(frozen=True)
class Lesson:
    key: str
    learner: str
    account: str
    domain: str
    band: str
    day: date
    actual_intentional_paid_home_instruction: bool
    independent_attempt_response_hint_and_corrective_practice: bool
    independent_approved_primary_mode_and_no_ineligible_takeover: bool
    fabricated_or_answer_without_practice_or_missing_evidence: bool

    def exact(self):
        return (self.actual_intentional_paid_home_instruction and self.independent_attempt_response_hint_and_corrective_practice
                and self.independent_approved_primary_mode_and_no_ineligible_takeover
                and not self.fabricated_or_answer_without_practice_or_missing_evidence)


@dataclass(frozen=True)
class Trial:
    provider: str
    quarter: int
    original_lessons: frozenset[str]
    population: tuple[Lesson,...]
    original_audit_ids: frozenset[str]
    audit: tuple[Lesson,...]
    independence_actual_grade_paid_entitlement_access_and_progress_verified: bool

    def __post_init__(self):
        for rows,scope in ((self.population,self.original_lessons),(self.audit,self.original_audit_ids)):
            if len(rows)!=len(scope) or {x.key for x in rows}!=scope:
                raise ValueError("Keep original learner lessons and independently selected audit sessions.")
            if any(x.domain not in DOMAINS or x.band not in BANDS or x.day.year!=2036 or (x.day.month-1)//3+1!=self.quarter for x in rows):
                raise ValueError("Keep original grades, domains and home instruction quarters.")
        by={r.key:r for r in self.population}
        if any(by.get(x.key)!=x for x in self.audit):
            raise ValueError("The independent session audit must come from original eligible population events.")

    def qualification(self):
        if not self.independence_actual_grade_paid_entitlement_access_and_progress_verified:
            return set()
        all_users=set()
        for domain in DOMAINS:
            sample=[r for r in self.audit if r.domain==domain]
            if (len(sample)<100 or {r.band for r in sample}!=BANDS or
                    10*sum(r.exact() for r in sample)<9*len(sample)):
                return set()
            by={}
            for r in self.population:
                if r.domain==domain and r.actual_intentional_paid_home_instruction and r.account:
                    by.setdefault((r.learner,r.account,r.band),[]).append(r)
            users={b:{key[0] for key,rows in by.items() if key[2]==b and len(rows)>=6 and (max(r.day for r in rows)-min(r.day for r in rows)).days>=28}
                   for b in BANDS}
            if min(map(len,users.values()))<30 or len(set.union(*users.values()))<200:
                return set()
            all_users|=set.union(*users.values())
        return all_users


@dataclass(frozen=True)
class Learning:
    domain: str
    covered_material_provider_ids: frozenset[str]
    original_bands: frozenset[str]
    assigned_exposure_weeks: int
    last_exposure: date
    delay_weeks_lower: Fraction
    delay_weeks_upper: Fraction
    latest_delayed_test: date
    independent_matching_tutor_training_dosage_and_baseline_verified: bool
    prespecified_unseen_unaided_transfer_blinded_and_original_itt: bool
    attrition_and_stress_assessment_and_product_equivalence_verified: bool
    observed_human_vs_usual_gain_sd: Fraction
    human_vs_usual_lower95_sd: Fraction
    difference_lower95_ai_minus_human_sd: Fraction
    audible_visual_technique_verified_and_delayed_new_passage: bool=False

    def passes(self,providers):
        return (self.covered_material_provider_ids==providers and self.original_bands==BANDS
                and self.assigned_exposure_weeks>=8 and self.last_exposure<=date(2036,12,31)
                and 4<=self.delay_weeks_lower<=self.delay_weeks_upper<=8
                and self.last_exposure<self.latest_delayed_test<=date(2037,2,28)
                and self.independent_matching_tutor_training_dosage_and_baseline_verified
                and self.prespecified_unseen_unaided_transfer_blinded_and_original_itt
                and self.attrition_and_stress_assessment_and_product_equivalence_verified
                and self.observed_human_vs_usual_gain_sd>=Fraction(15,100)
                and 0<self.human_vs_usual_lower95_sd<=self.observed_human_vs_usual_gain_sd
                and self.difference_lower95_ai_minus_human_sd>Fraction(-1,10))


@dataclass(frozen=True)
class Path:
    trials: tuple[Trial,...]
    learning: tuple[Learning,...]
    independently_verified_paid_providers: frozenset[str]
    distinct_u_s_grade_4_to_12_denominator: int | None=None
    independent_original_deduplication_and_matched_path: bool=False

    def score(self):
        providers=self.independently_verified_paid_providers
        if len(providers)!=2 or len(self.trials)!=4 or {(x.provider,x.quarter) for x in self.trials}!=set(product(providers,QUARTERS)):
            raise ValueError("Use two independent providers throughout both original quarters.")
        if len({x.domain for x in self.learning})!=len(self.learning) or any(x.domain not in DOMAINS for x in self.learning):
            raise ValueError("Retain one original independent comparison per domain.")
        users={(x.provider,x.quarter):x.qualification() for x in self.trials}
        quarter={q:len(set.union(*(g for (_,y),g in users.items() if q==y))) for q in QUARTERS}
        access=self.independent_original_deduplication_and_matched_path and all(len(x)>=1000 for x in users.values()) and min(quarter.values())>=10000
        measured={x.domain:x for x in self.learning if x.passes(providers)}
        broad=access and set(measured)==DOMAINS
        count=self.distinct_u_s_grade_4_to_12_denominator
        reach=(broad and count is not None and count>0 and max(quarter.values())<=count and 100*min(quarter.values())>=count)
        return dict(active_four_domains=access,all_four_delayed=broad,
                    tested_domains=set(measured) if access else set(),
                    validated_technique=broad and measured["music"].audible_visual_technique_verified_and_delayed_new_passage,
                    reach=reach)


def score(main, *, matched_hybrid=None, matched_conventional=None):
    result=main.score()
    hybrid=not result["all_four_delayed"] and matched_hybrid is not None and matched_hybrid.score()["all_four_delayed"]
    manual=(not result["all_four_delayed"] and not hybrid and matched_conventional is not None
            and matched_conventional.score()["all_four_delayed"])
    return dict(**result,ordered_hybrid=hybrid,ordered_conventional=manual)
