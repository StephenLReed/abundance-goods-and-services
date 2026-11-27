"""Score independently verified, originally admitted garment tasks and user reach."""

from dataclasses import dataclass
from math import isfinite

QUARTERS=(2,4)
FAMILIES=("overnight","home_made","fit","thermal","dual","same_garment")


def proportion(correct,total):
    return 0<total and 9*total<=10*correct<=10*total


@dataclass(frozen=True)
class ComparableTest:
    matched_environment_activity_base_clothing_and_validation: bool
    minimum_assigned_wear_minutes: float
    validated_heat_flow_direction_and_no_material_adverse_change: bool
    comfort_gain_seven_point_scale: float
    independent_lower95: float
    prespecified_missing_and_termination_method_verified: bool
    powered_heating_or_net_extraction_verified: bool=False

    def passed(self,powered=False):
        return (self.matched_environment_activity_base_clothing_and_validation
                and isfinite(self.minimum_assigned_wear_minutes) and self.minimum_assigned_wear_minutes>=20
                and self.validated_heat_flow_direction_and_no_material_adverse_change
                and .5<=self.comfort_gain_seven_point_scale<=6
                and 0<self.independent_lower95<=self.comfort_gain_seven_point_scale
                and self.prespecified_missing_and_termination_method_verified
                and (not powered or self.powered_heating_or_net_extraction_verified))


@dataclass(frozen=True)
class Task:
    key: str
    independently_timely_accepted_under_original_scope: bool
    fit_delta_of_named_loaded_dimension: float=0
    actual_reversible_approved_input_persisted_and_comfortable_in_two_positions: bool=False
    original_acceptance_to_handoff_hours: float | None=None
    actual_made_to_measure_initial_fit_verified: bool=False
    made_inside_counted_occupied_home_verified: bool=False
    mode: str | None=None
    real_named_zone_change_verified: bool=False
    same_verified_overnight_garment_with_fit_and_thermal_episode: bool=False

    def passed(self,family):
        if not self.independently_timely_accepted_under_original_scope:
            return False
        if family in ("overnight","home_made"):
            return (self.actual_made_to_measure_initial_fit_verified and self.original_acceptance_to_handoff_hours is not None
                    and 0<=self.original_acceptance_to_handoff_hours<=12
                    and (family=="overnight" or self.made_inside_counted_occupied_home_verified))
        fit=(isfinite(self.fit_delta_of_named_loaded_dimension) and self.fit_delta_of_named_loaded_dimension>=.03
             and self.actual_reversible_approved_input_persisted_and_comfortable_in_two_positions)
        if family=="fit":
            return fit
        thermal=self.mode in ("warm","cool") and self.real_named_zone_change_verified
        return thermal and (family!="same_garment" or fit and self.same_verified_overnight_garment_with_fit_and_thermal_episode)


@dataclass(frozen=True)
class Audit:
    quarter: int
    provider: str
    family: str
    original_ids: frozenset[str]
    tasks: tuple[Task,...]
    verified_scope_and_independent_paid_provider_operation: bool
    unresolved_material_safety_incident: bool
    matched_fit_maintenance_cycles: int=0
    warmed: ComparableTest | None=None
    cooled: ComparableTest | None=None

    def __post_init__(self):
        if len(self.tasks)!=len(self.original_ids) or {t.key for t in self.tasks}!=self.original_ids:
            raise ValueError("Retain all original admitted orders and tasks.")

    def passed(self):
        f=self.family
        if (self.quarter not in QUARTERS or f not in FAMILIES
                or not self.verified_scope_and_independent_paid_provider_operation
                or self.unresolved_material_safety_incident or len(self.tasks)<(100 if f in ("overnight","home_made") else 200)):
            return False
        if not proportion(sum(t.passed(f) for t in self.tasks),len(self.tasks)):
            return False
        if f in ("fit","same_garment") and self.matched_fit_maintenance_cycles<10:
            return False
        if f in ("thermal","dual","same_garment"):
            powered=f!="thermal"
            modes={t.mode for t in self.tasks}
            tests={"warm":self.warmed,"cool":self.cooled}
            if (not modes<=tests.keys() or powered and modes!={"warm","cool"}
                    or any(tests[m] is None or not tests[m].passed(powered) for m in modes)):
                return False
            if powered:
                for m in modes:
                    planned=[t for t in self.tasks if t.mode==m]
                    if not proportion(sum(t.passed(f) for t in planned),len(planned)):
                        return False
        return True


@dataclass(frozen=True)
class Wearer:
    key: str
    quarter: int
    provider: str
    family: str
    independently_verified_paid_us_user_and_result: bool
    first_fit_class: str | None=None
    original_wear_opportunities: int=0
    observed_weeks: int=0
    original_warming: int=0
    original_cooling: int=0
    traceable_same_garment_all_functions_and_first_fit: bool=False

    def passed(self):
        if not self.independently_verified_paid_us_user_and_result:
            return False
        if self.family in ("overnight","home_made"):
            return bool(self.first_fit_class)
        if self.original_wear_opportunities<10 or self.observed_weeks<4:
            return False
        if self.family=="same_garment":
            return (self.traceable_same_garment_all_functions_and_first_fit and self.first_fit_class is not None
                    and min(self.original_warming,self.original_cooling)>=5
                    and self.original_warming+self.original_cooling<=self.original_wear_opportunities)
        return True


def score(wearers,audits,*,representative_adult_population=None,independent_representative_counts=None,
          independently_matched_conventional_wardrobe=False,independently_matched_professional_alternative=False):
    if len({(a.provider,a.quarter,a.family) for a in audits})!=len(audits) or len({
            (u.key,u.provider,u.quarter,u.family) for u in wearers})!=len(wearers):
        raise ValueError("Use one distinct audit per provider-quarter-family and one row per qualifying wearer.")
    audits_passed={(a.provider,a.quarter,a.family) for a in audits if a.passed()}

    def outcomes(f,q):
        users={}
        for u in wearers:
            if u.family==f and u.quarter==q and (u.provider,q,f) in audits_passed and u.passed():
                users.setdefault(u.provider,{})[u.key]=u
        used=[values for values in users.values() if len(values)>=100]
        if len(used)<2 or len(set().union(*(set(value) for value in used)))<1000:
            return False
        return f not in ("overnight","home_made","same_garment") or len({
            wearer.first_fit_class for value in used for wearer in value.values()})>=2

    earned={f:all(outcomes(f,q) for q in QUARTERS) for f in FAMILIES}
    core=("overnight","fit","thermal")
    all_three=all(earned[f] for f in core)
    reach=bool(representative_adult_population and representative_adult_population>0 and independent_representative_counts
               and all(independent_representative_counts.get((f,q),0)*100>=representative_adult_population
                       and independent_representative_counts[f,q]<=representative_adult_population for f in core for q in QUARTERS))
    matched=not all_three and independently_matched_conventional_wardrobe
    return dict(**{**earned,"home_made":earned["overnight"] and earned["home_made"],
                         "dual":earned["thermal"] and earned["dual"],
                         "same_garment":all_three and earned["dual"] and earned["same_garment"]},
                all_three=all_three,representative_reach=all_three and reach,
                ordered_conventional=matched,ordered_professional=not all_three and not matched and independently_matched_professional_alternative)
