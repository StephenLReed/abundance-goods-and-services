"""Check distinct soil, textile strength and paid field-use evidence."""

from dataclasses import dataclass
from math import isfinite

CLASSES={"soil":("waterborne","cooking_oil"),"repair":("loaded_slit","garment_tear"),
         "ambient_repair":("loaded_slit","garment_tear")}
QUARTERS=(2,4)


def acceptable(passed,total):
    return 0<total and 9*total<=10*passed<=10*total


@dataclass(frozen=True)
class Observation:
    key: str
    material_class: str
    elapsed_hours: float
    independent_reference_and_complete_original_window: bool
    residual_soil_fraction: float | None=None
    blinded_appearance_grade_improvement: int=0
    innocuous_products_and_no_displaced_soil_verified: bool=False
    no_full_wash_prewash_scrub_or_external_service: bool=False
    matched_pristine_peak_load_fraction: float | None=None
    verified_original_load_bearing_damage_and_return_to_use: bool=False
    no_progressive_reopening: bool=False
    native_fabric_recovered_without_patch_or_new_thread: bool=False
    passive_ordinary_conditions_with_no_wearer_action_or_external_trigger: bool=False

    def passed(self,family):
        if not self.independent_reference_and_complete_original_window or not 0<=self.elapsed_hours<=24:
            return False
        if family=="soil":
            return (self.residual_soil_fraction is not None and 0<=self.residual_soil_fraction<=.50
                    and self.blinded_appearance_grade_improvement>=1
                    and self.innocuous_products_and_no_displaced_soil_verified and self.no_full_wash_prewash_scrub_or_external_service)
        return (self.matched_pristine_peak_load_fraction is not None and isfinite(self.matched_pristine_peak_load_fraction)
                and self.matched_pristine_peak_load_fraction>=.80
                and self.verified_original_load_bearing_damage_and_return_to_use and self.no_progressive_reopening
                and self.native_fabric_recovered_without_patch_or_new_thread
                and (family!="ambient_repair" or self.passive_ordinary_conditions_with_no_wearer_action_or_external_trigger))


@dataclass(frozen=True)
class Specimen:
    lot: str
    matched_care_stage: str
    observation: Observation


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    family: str
    model: str
    eligible_paid_scope_and_independent_adjudication_verified: bool
    matched_random_production_lots_and_controls_with_same_care_age: bool
    twenty_cycles_retained_required_specimen_scope: bool
    third_damage_repair_cycle_independently_reported: bool
    actual_original_assigned_challenges: tuple[Observation,...]
    natural_incidents: tuple[Observation,...]
    independently_selected_original_specimens: tuple[Specimen,...]
    traceable_original_cohorts_and_safe_exposure_verified: bool

    def passed(self):
        f=self.family
        if (self.quarter not in QUARTERS or f not in CLASSES or not self.eligible_paid_scope_and_independent_adjudication_verified
                or not self.matched_random_production_lots_and_controls_with_same_care_age
                or not self.twenty_cycles_retained_required_specimen_scope or not self.traceable_original_cohorts_and_safe_exposure_verified
                or f!="soil" and not self.third_damage_repair_cycle_independently_reported):
            return False
        field=self.actual_original_assigned_challenges+self.natural_incidents
        if (len(field)<100 or len({o.key for o in field})!=len(field)
                or any(o.material_class not in CLASSES[f] for o in field)):
            return False
        specimens=self.independently_selected_original_specimens
        if len({s.observation.key for s in specimens})!=len(specimens):
            raise ValueError("Use separate randomly sampled fresh and cared specimen rows.")
        for mode in CLASSES[f]:
            for is_natural,stream in ((False,self.actual_original_assigned_challenges),(True,self.natural_incidents)):
                original=[o for o in stream if o.material_class==mode]
                if is_natural and len(original)<30:
                    continue
                if not acceptable(sum(o.passed(f) for o in original),len(original)):
                    return False
            for stage in ("fresh","after_twenty"):
                tested=[s for s in specimens if s.matched_care_stage==stage and s.observation.material_class==mode]
                lots={s.lot for s in tested}
                if len(tested)<10 or len(lots)<3:
                    return False
                for lot in lots:
                    results=[s.observation for s in tested if s.lot==lot]
                    if not acceptable(sum(o.passed(f) for o in results),len(results)):
                        return False
        return True

    def natural_support(self):
        return {mode:sum(o.material_class==mode for o in self.natural_incidents) for mode in CLASSES[self.family]}


@dataclass(frozen=True)
class Wearer:
    key: str
    quarter: int
    provider: str
    family: str
    model: str
    original_wear_opportunities: int
    recorded_weeks: int
    verified_paid_ordinary_us_use: bool

    def passed(self):
        return self.verified_paid_ordinary_us_use and self.original_wear_opportunities>=10 and self.recorded_weeks>=4


def scoped_count(rows):
    providers={}
    for u in rows:
        providers.setdefault(u.provider,set()).add(u.key)
    eligible=[population for population in providers.values() if len(population)>=100]
    if len(eligible)<2:
        return 0
    return len(set().union(*eligible))


def score(wearers,audits,*,independent_adult_population=None,qualified_representative_counts=None,
          matched_treated_and_repair=False,matched_ordinary_and_repair=False):
    audit_keys={(a.provider,a.quarter,a.family,a.model) for a in audits}
    wearer_keys={(u.key,u.provider,u.quarter,u.family,u.model) for u in wearers}
    if len(audit_keys)!=len(audits) or len(wearer_keys)!=len(wearers):
        raise ValueError("Keep distinct wearer and original audit records for each version and quarter.")
    scope={(a.provider,a.quarter,a.family,a.model) for a in audits if a.passed()}
    earned={(f,q):[u for u in wearers if u.quarter==q and u.family==f and u.passed()
                 and (u.provider,u.quarter,u.family,u.model) in scope] for f in CLASSES for q in QUARTERS}
    base={f:all(scoped_count(earned[f,q])>=1000 for q in QUARTERS) for f in CLASSES}
    joint=base["soil"] and base["repair"]
    exact=True
    for q in QUARTERS:
        repaired={(u.key,u.provider,u.model) for u in earned["repair",q]}
        same=[u for u in earned["soil",q] if (u.key,u.provider,u.model) in repaired]
        exact=exact and scoped_count(same)>=1000
    reach=bool(independent_adult_population and independent_adult_population>0 and qualified_representative_counts
               and all(independent_adult_population<=100*qualified_representative_counts.get((f,q),0)
                       and qualified_representative_counts[f,q]<=independent_adult_population
                       for q in QUARTERS for f in ("soil","repair")))
    alternate=not joint and matched_treated_and_repair
    return dict(soil=base["soil"],repair=base["repair"],joint=joint,same_model=joint and exact,
                ambient=base["repair"] and base["ambient_repair"],reach=joint and reach,
                ordered_treated=alternate,ordered_ordinary=not joint and not alternate and matched_ordinary_and_repair)
