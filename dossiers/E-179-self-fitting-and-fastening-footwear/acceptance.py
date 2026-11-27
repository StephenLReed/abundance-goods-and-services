"""Score verified pair closure, prospective fit adjustment and safe release."""

from dataclasses import dataclass
from itertools import product


QUARTERS=(2,4)
FEET=("left","right")
ZONES=("heel_midfoot","forefoot")


def meets(correct,total):
    return 0<total and 9*total<=10*correct<=10*total


@dataclass(frozen=True)
class Wearer:
    key: str
    quarter: int
    provider: str
    pair: str
    paid_ordinary_us_repeat_use_verified: bool
    original_don_wear_doff: int
    weeks: int
    original_post_closure_fit_opportunities: int
    both_zones_and_feet_on_same_pair_exercised: bool
    independent_offline_same_scope_and_recovery: bool=False

    def passed(self):
        return self.paid_ordinary_us_repeat_use_verified and self.original_don_wear_doff>=20 and self.weeks>=6


@dataclass(frozen=True)
class Episode:
    key: str
    enrolled_wearer: str
    both_feet_actual_sensor_trigger_and_powered_closure_without_manual_prompt: bool
    longest_insertion_to_secure_seconds: float
    independent_ordinary_secure_wear_and_release: bool

    def passed(self):
        return (self.both_feet_actual_sensor_trigger_and_powered_closure_without_manual_prompt
                and 0<=self.longest_insertion_to_secure_seconds<=10 and self.independent_ordinary_secure_wear_and_release)


@dataclass(frozen=True)
class FitObservation:
    key: str
    condition: str
    foot: str
    zone: str
    randomized_nontrigger: bool
    verified_original_motion_or_intentional_no_change_accepted: bool


@dataclass(frozen=True)
class Benefit:
    trigger: str
    independent_crossover_competent_fixed_fit_and_same_activity_verified: bool
    preregistered_minimum_gain: float
    observed_practical_gain: float
    lower95: float
    no_meaningful_heel_stability_loss: bool

    def passed(self):
        return (self.independent_crossover_competent_fixed_fit_and_same_activity_verified
                and 0<self.preregistered_minimum_gain<=self.observed_practical_gain
                and 0<self.lower95<=self.observed_practical_gain
                and self.no_meaningful_heel_stability_loss)


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    original_episode_ids: frozenset[str]
    original_episodes: tuple[Episode,...]
    independent_prospective_paid_scope_version_and_validation: bool
    no_unresolved_material_safety_and_normal_exhausted_and_offline_release: bool
    durable_cycles_with_matched_environmental_exposure: int
    declared_triggers: frozenset[str]=frozenset()
    original_fit_cells: frozenset[tuple[str,str,str]]=frozenset()
    observations: tuple[FitObservation,...]=()
    benefits: tuple[Benefit,...]=()
    reset_and_new_unpaired_offline_verified_weeks: int=0

    def __post_init__(self):
        if len(self.original_episodes)!=len(self.original_episode_ids) or {e.key for e in self.original_episodes}!=self.original_episode_ids:
            raise ValueError("Retain all original paid episodes including aborts and failures.")
        cells={(o.key,o.foot,o.zone) for o in self.observations}
        if len(cells)!=len(self.observations) or cells!=self.original_fit_cells:
            raise ValueError("Give one original registered foot-zone record for each assigned opportunity.")

    def closure(self):
        return (self.quarter in QUARTERS and self.independent_prospective_paid_scope_version_and_validation
                and self.no_unresolved_material_safety_and_normal_exhausted_and_offline_release
                and self.durable_cycles_with_matched_environmental_exposure>=1000 and len(self.original_episodes)>=200
                and len({e.enrolled_wearer for e in self.original_episodes})>=40
                and meets(sum(e.passed() for e in self.original_episodes),len(self.original_episodes)))

    def fit(self):
        if not self.closure() or not self.declared_triggers or not self.declared_triggers<={b.trigger for b in self.benefits if b.passed()}:
            return False
        if any(o.condition not in self.declared_triggers or o.foot not in FEET or o.zone not in ZONES
               for o in self.observations):
            return False
        for trigger in self.declared_triggers:
            controls={o.key for o in self.observations if o.condition==trigger and o.randomized_nontrigger}
            if len(controls)<25:
                return False
            for foot,zone,control in product(FEET,ZONES,(False,True)):
                rows=[o for o in self.observations if (o.condition,o.foot,o.zone,o.randomized_nontrigger)==(trigger,foot,zone,control)]
                if (not control and len(rows)<25) or not meets(sum(o.verified_original_motion_or_intentional_no_change_accepted
                                                                 for o in rows),len(rows)):
                    return False
        return True


def scope(users):
    groups={}
    for u in users:
        groups.setdefault(u.provider,set()).add(u.key)
    accepted=[v for v in groups.values() if len(v)>=100]
    return len(accepted)>=2 and len(set().union(*accepted))>=1000


def score(users,audits, *, independent_adult_population=None, representative_paid_repeat_counts=None,
          matched_passive_and_manual_fit=False,matched_conventional=False):
    if len({(u.key,u.quarter,u.provider) for u in users})!=len(users) or len({(a.provider,a.quarter) for a in audits})!=len(audits):
        raise ValueError("One original wearer-pair and provider audit per quarter.")
    valid={(a.provider,a.quarter):a for a in audits if a.closure()}
    fitted={key for key,a in valid.items() if a.fit()}
    closure=all(scope(u for u in users if u.quarter==q and u.passed() and (u.provider,q) in valid) for q in QUARTERS)
    adaptive=[u for u in users if u.passed() and (u.provider,u.quarter) in fitted
              and u.original_post_closure_fit_opportunities>=10 and u.both_zones_and_feet_on_same_pair_exercised]
    both=closure and all(scope(u for u in adaptive if u.quarter==q) for q in QUARTERS)
    offline=both and all(scope(u for u in adaptive if u.quarter==q and u.independent_offline_same_scope_and_recovery
                               and valid[u.provider,q].reset_and_new_unpaired_offline_verified_weeks>=6) for q in QUARTERS)
    reach=(bool(independent_adult_population and independent_adult_population>0 and representative_paid_repeat_counts)
           and all(independent_adult_population<=100*representative_paid_repeat_counts.get(q,0)
                   and representative_paid_repeat_counts[q]<=independent_adult_population for q in QUARTERS))
    passive=not both and matched_passive_and_manual_fit
    return dict(closure=closure,adaptive=both,offline=offline,representative_reach=both and reach,
                ordered_passive=passive,ordered_manual=not both and not passive and matched_conventional)
