"""Audit paid facility inspections and adjudicated benign conditions."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import combinations


@dataclass(frozen=True)
class Mission:
    original_id: str
    day: date
    signed_endpoint: bool
    completed: bool
    manual_or_abandoned: bool
    unsafe: bool
    approved_stepping_and_transfer: bool = False
    crown_height_m: float = 0
    crown_used: bool = False
    approved_arm_used_from_stowed: str = ""

    def qualifies(self, mode):
        return (self.signed_endpoint and self.completed and not self.unsafe
                and (mode == "fixed" or not self.manual_or_abandoned))


@dataclass(frozen=True)
class Observation:
    original_id: str
    exception: bool
    referred: bool
    independently_validated_disposition: bool


@dataclass(frozen=True)
class Site:
    id: str
    controlling_buyer: str
    mode: str
    starting: date
    paid_days: int
    eligible_us_property: bool
    estate_private: bool
    original_records_verified: bool
    serious_robot_injury: bool
    human_review_and_disposition: bool
    four_wheel_feet_and_wheel_lock: bool
    rising_sensor_ring_on_stalk: bool
    two_qualified_stowed_telescoping_arms: bool
    authorized_arms: frozenset[str]
    missions: tuple[Mission, ...]
    observations: tuple[Observation, ...]

    def qualifies(self, level):
        end = self.starting+timedelta(days=59)
        if (level not in ("core","wheel","crown","arm") or self.starting.year != 2036 or end.year != 2036
                or not self.eligible_us_property or not self.id or not self.controlling_buyer
                or self.paid_days < 60 or not self.original_records_verified or self.serious_robot_injury
                or not self.human_review_and_disposition or len(self.missions) < 100
                or not unique(self.missions) or not unique(self.observations)
                or not all(self.starting <= row.day <= end for row in self.missions)):
            return False
        audited = [row for row in self.missions[:100] if row.qualifies(self.mode)]
        exceptions = [row for row in self.observations if row.exception]
        routine = [row for row in self.observations if not row.exception]
        referred = sum(row.referred and row.independently_validated_disposition for row in exceptions)
        cleared = sum(not row.referred and row.independently_validated_disposition for row in routine)
        if (len(audited) < 85 or len(exceptions) < 30 or len(routine) < 90
                or 100*referred < 80*len(exceptions) or 100*cleared < 85*len(routine)):
            return False
        if level == "core":
            return True
        if not self.four_wheel_feet_and_wheel_lock or sum(row.approved_stepping_and_transfer for row in audited) < 20:
            return False
        if level == "wheel":
            return True
        if not self.rising_sensor_ring_on_stalk or sum(row.crown_used and row.crown_height_m >= 1.4 for row in audited) < 20:
            return False
        if level == "crown":
            return True
        return (self.two_qualified_stowed_telescoping_arms and len(self.authorized_arms) >= 2
                and sum(bool(row.approved_arm_used_from_stowed and
                             row.approved_arm_used_from_stowed in self.authorized_arms) for row in audited) >= 20)

    def evidenced_arms(self):
        return {row.approved_arm_used_from_stowed for row in self.missions[:100]
                if row.qualifies(self.mode) and row.approved_arm_used_from_stowed in self.authorized_arms}


def unique(records):
    keys = [x.original_id for x in records]
    return all(keys) and len(keys) == len(set(keys))


def pairs(sites, mode="mobile", level="core", estate=False):
    site_ids = [s.id for s in sites]
    if len(set(site_ids)) != len(site_ids):
        return ()
    candidates = [s for s in sites if s.mode == mode and s.qualifies(level)]
    return tuple((a.id,b.id) for a,b in combinations(candidates,2)
                 if a.starting == b.starting and a.controlling_buyer != b.controlling_buyer
                 and (not estate or a.estate_private or b.estate_private)
                 and (level != "arm" or len(a.evidenced_arms() | b.evidenced_arms()) >= 2))


def fixture(n, completed=91, referred=26, cleared=82, steps=23, crowns=22, arms=21, estate=False, mode="mobile"):
    start = date(2036,6,1)
    missions = tuple(Mission(f"mission-{i}",start+timedelta(days=i*60//100),True,i<completed,
                             mode=="fixed",False,i<steps,1.45,i<crowns,
                             ("left","right")[i % 2] if i<arms else "") for i in range(100))
    observations = tuple(Observation(f"obs-{i}",i<30,i<referred if i<30 else i>=30+cleared,True)
                         for i in range(120))
    return Site(f"property-{n}",f"buyer-{n}",mode,start,60,True,estate,True,False,True,
                bool(steps),bool(crowns),bool(arms),frozenset(("left","right")),missions,observations)


def self_test():
    a,b=fixture(1,estate=True),fixture(2)
    assert pairs((a,b),level="arm",estate=True)
    assert not pairs((a,replace(b,serious_robot_injury=True)))
    assert not pairs((a,replace(b,controlling_buyer=a.controlling_buyer)))
    assert not pairs((a,fixture(2,84)))
    assert not pairs((a,fixture(2,referred=23)))
    assert not pairs((a,fixture(2,cleared=76)))
    assert not pairs((a,fixture(2,steps=19)),level="wheel")
    assert not pairs((a,fixture(2,crowns=19)),level="crown")
    assert not pairs((a,fixture(2,arms=19)),level="arm")
    both_left=tuple(replace(m,approved_arm_used_from_stowed="left") for m in b.missions)
    assert not pairs((replace(a,missions=both_left),replace(b,missions=both_left)),level="arm")
    fixed=[fixture(i,mode="fixed") for i in (3,4)]
    assert pairs(fixed,mode="fixed")
    assert not pairs(fixed)


if __name__=="__main__":
    self_test()
