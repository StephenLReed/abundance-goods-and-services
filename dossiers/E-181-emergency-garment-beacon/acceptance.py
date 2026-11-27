"""Score independently observed beacon, trigger and responder outcomes."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import product

QUARTERS=(2,4)
CELLS=tuple(product(("indoor","outdoor"),("dim","bright_clutter"),("human","machine")))
NEGATIVE=("default_off","invalid_sender","wrong_garment","expired","after_resolution")


def enough(correct,total):
    return 0<total and 9*total<=10*correct<=10*total


@dataclass(frozen=True)
class Optical:
    key: str
    cell: tuple[str,str,str]
    distance_m: float
    original_right_wearer_and_assistance_independently_confirmed: bool


@dataclass(frozen=True)
class Route:
    key: str
    mode: str
    independent_accepted_and_correct_white: bool
    actual_input_to_light_seconds: float
    original_command_issuance_to_light_seconds: float | None=None
    validated_local_no_network: bool=False
    no_unauthorized_activation: bool=False


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    independently_verified_paid_scope_and_integrated_white_with_safe_glare: bool
    measured_aged_and_new_reserve_minutes: float
    independently_validated_aged_care_cycles: int
    optical_ids: frozenset[str]
    optical: tuple[Optical,...]
    route_ids: frozenset[str]
    routes: tuple[Route,...]
    independent_distractors_negative_views_and_comparator_verified: bool
    independent_incident_authority_test_live_and_resolution_validated: bool
    confirmed_resolution_to_suppression_seconds: tuple[float,...]

    def __post_init__(self):
        for original,rows in ((self.optical_ids,self.optical),(self.route_ids,self.routes)):
            if len(rows)!=len(original) or {r.key for r in rows}!=original:
                raise ValueError("Keep complete original positive and negative assignments.")

    def optics(self):
        if (self.quarter not in QUARTERS or len(self.optical)<200
                or not self.independently_verified_paid_scope_and_integrated_white_with_safe_glare
                or not self.independent_distractors_negative_views_and_comparator_verified
                or self.measured_aged_and_new_reserve_minutes<30 or self.independently_validated_aged_care_cycles<20
                or any(x.cell not in CELLS for x in self.optical)):
            return False
        for cell in CELLS:
            rows=[r for r in self.optical if r.cell==cell]
            radius=10 if cell[0]=="indoor" else 30
            if len(rows)<25 or not enough(sum(r.original_right_wearer_and_assistance_independently_confirmed
                                               and r.distance_m>=radius for r in rows),len(rows)):
                return False
        return True

    def trigger(self,mode):
        rows=[r for r in self.routes if r.mode==mode]
        def credited(r):
            return (r.independent_accepted_and_correct_white and 0<=r.actual_input_to_light_seconds<=2
                    and (mode=="local" or r.original_command_issuance_to_light_seconds is not None
                         and r.actual_input_to_light_seconds<=r.original_command_issuance_to_light_seconds<=10))
        if len(rows)<100 or not enough(sum(credited(r) for r in rows),len(rows)):
            return False
        if mode=="local":
            offline=[r for r in rows if r.validated_local_no_network]
            if len(offline)<25 or not enough(sum(credited(r) for r in offline),len(offline)):
                return False
        return True

    def negatives(self):
        for mode in NEGATIVE:
            rows=[r for r in self.routes if r.mode==mode]
            if len(rows)<25 or not all(r.no_unauthorized_activation for r in rows):
                return False
        return (bool(self.confirmed_resolution_to_suppression_seconds)
                and all(0<=s<=2 for s in self.confirmed_resolution_to_suppression_seconds))


@dataclass(frozen=True)
class Wearer:
    key: str
    provider: str
    quarter: int
    independently_paid_us_same_model_real_wear: bool
    original_armed_hours_with_power: float
    armed_days: int
    observed_weeks: int
    same_sold_garment_has_both_qualified_trigger_routes: bool

    def passed(self):
        return (self.independently_paid_us_same_model_real_wear and self.original_armed_hours_with_power>=20
                and self.armed_days>=10 and self.observed_weeks>=4)


@dataclass(frozen=True)
class Danger:
    independently_opted_in_matched_provider_quarters_scope_and_no_duplicate_or_training_reuse: bool
    independent_natural_target_incidents: int
    correct_danger_activations: int
    cluster_aware_sensitivity_lower_one_sided_95: float
    actual_nonincident_armed_hours: float
    cluster_aware_false_light_upper_per_10000h: float

    def passed(self):
        return (self.independently_opted_in_matched_provider_quarters_scope_and_no_duplicate_or_training_reuse
                and self.independent_natural_target_incidents>=50
                and enough(self.correct_danger_activations,self.independent_natural_target_incidents)
                and .80<=self.cluster_aware_sensitivity_lower_one_sided_95<=self.correct_danger_activations/self.independent_natural_target_incidents
                and self.actual_nonincident_armed_hours>0 and 0<=self.cluster_aware_false_light_upper_per_10000h<=1)


@dataclass(frozen=True)
class Drill:
    key: str
    organization: str
    mode: str
    actual_acknowledged_dispatch_and_correct_localization_within_registered_clock: bool


@dataclass(frozen=True)
class Response:
    provider: str
    quarter: int
    original_ids: frozenset[str]
    original_drills: tuple[Drill,...]
    matched_independent_randomized_and_valid_original_clock: bool
    verified_gain_fraction: float
    verified_gain_lower95: float

    def passed(self,organizations):
        trials=self.original_drills
        if (len(trials)!=len(self.original_ids) or {r.key for r in trials}!=self.original_ids
                or not self.matched_independent_randomized_and_valid_original_clock or len(trials)<100
                or not .20<=self.verified_gain_fraction<=1 or not 0<self.verified_gain_lower95<=self.verified_gain_fraction
                or any(r.organization not in organizations or r.mode not in ("local","fleet") for r in trials)):
            return False
        for org,mode in product(organizations,("local","fleet")):
            rows=[r for r in trials if (r.organization,r.mode)==(org,mode)]
            if len(rows)<25 or not enough(sum(r.actual_acknowledged_dispatch_and_correct_localization_within_registered_clock
                                                for r in rows),len(rows)):
                return False
        return True


def eligible(users):
    by=defaultdict(set)
    for u in users:
        by[u.provider].add(u.key)
    accepted={p:ids for p,ids in by.items() if len(ids)>=100}
    return accepted if len(accepted)>=2 and len(set().union(*accepted.values()))>=1000 else {}


def score(users,audits,*,independent_responder_organizations=frozenset(),danger=None,responses=(),
          matched_pooled_live_dispatch_exposure_hours=0,independent_cluster_aware_erroneous_dispatch_upper_per100k=None,
          independent_us_adults=None,independent_representative_repeat_counts=None,
          matched_removable=False,matched_ordinary=False):
    if len({(a.provider,a.quarter) for a in audits})!=len(audits) or len({(u.key,u.provider,u.quarter) for u in users})!=len(users):
        raise ValueError("Use one original wearer and provider audit per quarter.")
    local={(a.provider,a.quarter) for a in audits if a.optics() and a.trigger("local") and a.negatives()}
    dual={(a.provider,a.quarter) for a in audits if (a.provider,a.quarter) in local and a.trigger("fleet")
          and a.independent_incident_authority_test_live_and_resolution_validated}
    wear=[u for u in users if u.passed()]
    local_pass=all(eligible(u for u in wear if u.quarter==q and (u.provider,q) in local) for q in QUARTERS)
    valid={q:[u for u in wear if u.quarter==q and (u.provider,q) in dual and u.same_sold_garment_has_both_qualified_trigger_routes]
           for q in QUARTERS}
    both=local_pass and len(independent_responder_organizations)>=2 and all(eligible(valid[q]) for q in QUARTERS)
    response={(r.provider,r.quarter) for r in responses if r.passed(independent_responder_organizations)}
    upper=independent_cluster_aware_erroneous_dispatch_upper_per100k
    response_pass=(both and matched_pooled_live_dispatch_exposure_hours>0 and upper is not None and 0<=upper<=1
                   and all(eligible(u for u in valid[q] if (u.provider,q) in response) for q in QUARTERS))
    reach=(bool(independent_us_adults and independent_us_adults>0 and independent_representative_repeat_counts)
           and all(independent_us_adults<=100*independent_representative_repeat_counts.get(q,0)
                   and independent_representative_repeat_counts[q]<=independent_us_adults for q in QUARTERS))
    accessory=not both and matched_removable
    return dict(local=local_pass,dual=both,danger=both and danger is not None and danger.passed(),response=response_pass,
                reach=both and reach,ordered_removable=accessory,ordered_ordinary=not both and not accessory and matched_ordinary)
