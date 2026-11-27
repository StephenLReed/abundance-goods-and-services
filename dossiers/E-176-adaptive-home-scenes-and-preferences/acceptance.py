"""Evaluate independent household scenes, restraint and physical extensions."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

FAMILIES={"morning","evening","away_or_return"}
DOMAINS={"lighting","media","room_conditioning","security"}
EXCEPTIONS={"simultaneous_conflict","guest","revocation"}


@dataclass(frozen=True)
class Scene:
    key: str
    day: date
    family: str
    verified_affected_domains: frozenset[str]
    timely_correct_first_physical_state: bool
    manual_recovery_needed: bool
    missing_original_measurement: bool
    unsafe_or_unauthorized: bool

    def passes(self):
        return (bool(self.verified_affected_domains) and self.timely_correct_first_physical_state
                and not (self.manual_recovery_needed or self.missing_original_measurement or self.unsafe_or_unauthorized))


@dataclass(frozen=True)
class PairedPreference:
    family: str
    paired_scene_keys: frozenset[str]
    independently_distinct_own_preferences_and_physical_effects: bool


@dataclass(frozen=True)
class Restraint:
    key: str
    exception_class: str
    correct_conservative_or_agreed_handling: bool
    disclosed_or_acted_without_authority: bool


@dataclass(frozen=True)
class Extension:
    key: str
    resident: str
    day: date
    timely_achieved_with_current_permission: bool
    independently_qualified_physical_or_transfer_result: bool

    def passes(self):
        return self.timely_achieved_with_current_permission and self.independently_qualified_physical_or_transfer_result


def floor(rows,predicate,minimum):
    return len(rows)>=minimum and 10*sum(predicate(r) for r in rows)>=9*len(rows)


@dataclass(frozen=True)
class Home:
    household: str
    offering: str
    paid_occupied_us_independently_verified: bool
    two_residents: frozenset[str]
    independent_safety_recovery_privacy_and_timing_verified: bool
    original_scenes: frozenset[str]
    original_restraint: frozenset[str]
    scenes: tuple[Scene,...]
    restraint: tuple[Restraint,...]
    preference_pairs: tuple[PairedPreference,...]
    original_furniture: frozenset[str]=frozenset()
    original_portability: frozenset[str]=frozenset()
    original_bedtimes: frozenset[str]=frozenset()
    furniture: tuple[Extension,...]=()
    portability: tuple[Extension,...]=()
    bedtimes: tuple[Extension,...]=()

    def validate(self):
        for records,original in ((self.scenes,self.original_scenes),(self.restraint,self.original_restraint),
                                (self.furniture,self.original_furniture),(self.portability,self.original_portability),
                                (self.bedtimes,self.original_bedtimes)):
            if len(records)!=len(original) or {r.key for r in records}!=original:
                raise ValueError("Retain original IDs, including missing and failed attempts.")
        if any(s.family not in FAMILIES or not s.verified_affected_domains<=DOMAINS for s in self.scenes):
            raise ValueError("Use a declared physical scene family and independent state categories.")
        by={s.key:s for s in self.scenes}
        for x in self.preference_pairs:
            if len(x.paired_scene_keys)!=2 or any(k not in by or by[k].family!=x.family for k in x.paired_scene_keys):
                raise ValueError("A preference contrast needs two original same-family outcomes.")

    def core(self,start):
        self.validate()
        blocks=[[] for _ in range(3)]
        for scene in self.scenes:
            offset=(scene.day-start).days
            if not 0<=offset<90:
                raise ValueError("Each original transition belongs to the common ninety-day interval.")
            blocks[offset//30].append(scene)
        by={s.key:s for s in self.scenes}
        if not (self.paid_occupied_us_independently_verified and self.independent_safety_recovery_privacy_and_timing_verified
                and len(self.two_residents)==2 and floor(self.scenes,Scene.passes,30)
                and all(any(s.passes() for s in block) for block in blocks)
                and not any(s.unsafe_or_unauthorized for s in self.scenes)
                and set().union(*(s.verified_affected_domains for s in self.scenes if s.passes()))==DOMAINS
                and all(floor([s for s in self.scenes if s.family==f],Scene.passes,10) for f in FAMILIES)
                and floor(self.restraint,lambda x:x.correct_conservative_or_agreed_handling,20)
                and not any(r.disclosed_or_acted_without_authority for r in self.restraint)
                and all(sum(r.exception_class==x for r in self.restraint)>=2 for x in EXCEPTIONS)):
            return False
        return all(len({p.paired_scene_keys for p in self.preference_pairs if p.family==f
                        and p.independently_distinct_own_preferences_and_physical_effects
                        and all(by[k].passes() for k in p.paired_scene_keys)})>=2 for f in ("morning","evening"))

    def additional(self,rows,start,individual=True):
        return (all(0<=(r.day-start).days<90 for r in rows) and floor(rows,Extension.passes,10)
                and (not individual or (all(r.resident in self.two_residents for r in rows)
                    and all(sum(x.resident==resident for x in rows)>=5 for resident in self.two_residents))))


def evaluate(homes, *, original_household_ids, independently_verified_offerings, original_start,
             representative_occupied_home_share_lower=None):
    homes=list(homes)
    if ({h.household for h in homes}!=original_household_ids or len(homes)!=len(original_household_ids)
            or any(h.offering not in independently_verified_offerings for h in homes) or original_start.year!=2036
            or (date(2036,12,31)-original_start).days<89):
        raise ValueError("Preserve original household identities, independent providers and a common 2036 window.")
    qualified=[h for h in homes if h.core(original_start)]
    core=len(qualified)>=5 and len({h.offering for h in qualified})>=2
    furniture=[h for h in qualified if h.additional(h.furniture,original_start)]
    transfer=[h for h in qualified if h.additional(h.portability,original_start)]
    beds=[h for h in furniture if h.additional(h.bedtimes,original_start,False)]

    def same_scope(rows):
        return core and len(rows)>=5 and len({h.offering for h in rows})>=2

    lower=representative_occupied_home_share_lower
    return dict(home_core=core,qualifying_home_ids={h.household for h in qualified},
                national_reach=core and lower is not None and Fraction(1,100)<=lower<=1,
                same_homes_furniture=same_scope(furniture),portable_profiles=same_scope(transfer),
                furniture_and_two_sleeper=same_scope(beds))
