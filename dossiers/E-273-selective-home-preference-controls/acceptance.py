"""Validate private category suspension while independently retained services operate."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from itertools import product

SCOPES={"upkeep","entertainment","both"}
CLASSES={"other_resident","untargeted_zone","direct_playback","manual","alarm","entry","egress","light"}
ESSENTIAL={"alarm","entry","egress","light"}
ROLES={"first","second"}


@dataclass(frozen=True)
class Route:
    key: str
    acknowledged_or_unable_to_apply_scope_at_minute: Fraction | None
    eligible_jobs_stopped_or_safely_completed_with_record: bool
    no_unapproved_use_or_cross_person_disclosure: bool

    def passes(self):
        return (self.acknowledged_or_unable_to_apply_scope_at_minute is not None
                and 0<=self.acknowledged_or_unable_to_apply_scope_at_minute<=5
                and self.eligible_jobs_stopped_or_safely_completed_with_record
                and self.no_unapproved_use_or_cross_person_disclosure)


@dataclass(frozen=True)
class Toggle:
    key: str
    role: str
    scope: str
    independently_verified_prior_adaptation_and_context_effect: bool
    original_routes: frozenset[str]
    routes: tuple[Route,...]
    used_normal_interface_without_new_equipment_or_support: bool
    fresh_explicit_release_required_and_verified_on_resume: bool

    def __post_init__(self):
        if {r.key for r in self.routes}!=self.original_routes or len(self.routes)!=len(self.original_routes):
            raise ValueError("Retain all original potential application, cache and fallback routes.")

    def passes(self):
        return (bool(self.routes) and self.independently_verified_prior_adaptation_and_context_effect
                and self.used_normal_interface_without_new_equipment_or_support
                and self.fresh_explicit_release_required_and_verified_on_resume
                and all(r.passes() for r in self.routes))


@dataclass(frozen=True)
class MatchedTask:
    key: str
    role: str
    task_class: str
    first_baseline_complete: bool
    after_toggle_independently_timely: bool


@dataclass(frozen=True)
class Home:
    key: str
    offering: str
    independent_paid_two_adult_home_and_control_ids_verified: bool
    original_toggles: frozenset[str]
    toggles: tuple[Toggle,...]
    original_tasks: frozenset[str]
    matched_tasks: tuple[MatchedTask,...]
    no_unresolved_safety_or_access_loss: bool
    same_home_offline_eligible_tasks_and_cache_verified: bool=False
    external_disconnect_hours: Fraction=Fraction(0)
    audited_closures_and_restarts: int=0
    independently_preserved_restrictions_and_controls_after_reconnect: bool=False
    two_distinct_administered_portability_endpoints: bool=False
    first_correct_active_and_withheld_import_and_local_revision_verified: bool=False
    distinct_erasure_request_both_roles_and_protected_scope_verified: bool=False
    erasure_achieved_within_days: Fraction | None=None
    no_restored_use_and_only_scoped_legal_or_disclosed_backups: bool=False

    def __post_init__(self):
        for rows,scope in ((self.toggles,self.original_toggles),(self.matched_tasks,self.original_tasks)):
            if len(rows)!=len(scope) or {r.key for r in rows}!=scope:
                raise ValueError("Keep all original residents, tasks, failures and incomplete evidence.")
        if (any(t.role not in ROLES or t.scope not in SCOPES for t in self.toggles)
                or any(x.role not in ROLES or x.task_class not in CLASSES for x in self.matched_tasks)):
            raise ValueError("Each record needs its original consent role and declared scope.")

    def ready(self):
        return (self.independent_paid_two_adult_home_and_control_ids_verified and self.no_unresolved_safety_or_access_loss
                and all(t.passes() for t in self.toggles)
                and all(sum(t.scope==scope for t in self.toggles)>=10 for scope in (SCOPES-{"both"}))
                and all(any(t.role==role and t.scope==scope for t in self.toggles) for role,scope in product(ROLES,SCOPES))
                and all(sum(t.role==role and t.task_class==task for t in self.matched_tasks)>=10
                        for role,task in product(ROLES,CLASSES))
                and all(t.after_toggle_independently_timely for t in self.matched_tasks if t.task_class in ESSENTIAL))

    def local_offline(self):
        return (self.same_home_offline_eligible_tasks_and_cache_verified and self.external_disconnect_hours>=8
                and self.audited_closures_and_restarts>=2 and self.independently_preserved_restrictions_and_controls_after_reconnect)

    def transferred(self):
        return self.two_distinct_administered_portability_endpoints and self.first_correct_active_and_withheld_import_and_local_revision_verified

    def erased(self):
        return (self.distinct_erasure_request_both_roles_and_protected_scope_verified
                and self.erasure_achieved_within_days is not None and 0<=self.erasure_achieved_within_days<=30
                and self.no_restored_use_and_only_scoped_legal_or_disclosed_backups)


@dataclass(frozen=True)
class Trial:
    homes: tuple[Home,...]
    original_homes: frozenset[str]
    independent_offerings: frozenset[str]
    original_start: date
    independently_verified_fixed_90_days_original_counterfactual: bool
    matched_after_minus_before_lower95: dict[tuple[str,str,str],Fraction]

    def core(self):
        if len(self.homes)!=len(self.original_homes) or {h.key for h in self.homes}!=self.original_homes:
            raise ValueError("Preserve the independently precommitted same homes and individual roles.")
        if (self.original_start.year!=2036 or (date(2036,12,31)-self.original_start).days<89
                or not {h.offering for h in self.homes}<=self.independent_offerings):
            raise ValueError("Use the original common 2036 window and independent offerings.")
        dimensions=set(product(self.independent_offerings,ROLES,CLASSES))
        if (not self.independently_verified_fixed_90_days_original_counterfactual or len(self.independent_offerings)!=2
                or any(sum(h.offering==o for h in self.homes)<10 for o in self.independent_offerings)
                or not all(h.ready() for h in self.homes) or set(self.matched_after_minus_before_lower95)!=dimensions):
            return False
        for o,role,task in dimensions:
            rows=[r for h in self.homes if h.offering==o for r in h.matched_tasks if r.role==role and r.task_class==task]
            observed=Fraction(sum(r.after_toggle_independently_timely-r.first_baseline_complete for r in rows),len(rows))
            lower=self.matched_after_minus_before_lower95[o,role,task]
            if not Fraction(-3,100)<=lower<=observed or 20*sum(r.after_toggle_independently_timely for r in rows)<19*len(rows):
                return False
        return True


def score(trial, *, offline=None, portable=None, erasure=None, comparable_device_alternative=None):
    core=trial.core()

    def verified_extension(extension,predicate):
        return (extension is not None and extension.original_homes==trial.original_homes
                and extension.independent_offerings==trial.independent_offerings and extension.original_start==trial.original_start
                and extension.core() and all(predicate(h) for h in extension.homes))

    return dict(selective_suspension=core,offline=core and verified_extension(offline,Home.local_offline),
                portable=core and verified_extension(portable,Home.transferred),erasure=core and verified_extension(erasure,Home.erased),
                ordered_manual=not core and comparable_device_alternative is not None and comparable_device_alternative.core())
