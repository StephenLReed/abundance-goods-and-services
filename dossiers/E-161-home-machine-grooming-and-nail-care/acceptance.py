"""Score original paid home grooming appointments and representative activity."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import combinations

BASE = frozenset(("style","shorten","finish"))
FAMILIES = BASE | {"full_cut","file_trim"}


@dataclass(frozen=True)
class Appointment:
    original_id: str
    day: date
    user: str
    independent_appearance_and_scope: bool
    timely_and_damage_free: bool
    consent_and_stop_verified: bool
    mode_actor_verified: bool
    continuous_manual_guidance_or_rescue: bool
    approved_preset: str = ""
    elapsed_minutes: float = 30
    active_household_minutes: float = 8

    def passes(self, mode):
        return (bool(self.original_id) and bool(self.user) and self.independent_appearance_and_scope
                and self.timely_and_damage_free and self.consent_and_stop_verified and self.mode_actor_verified
                and (mode != "machine" or not self.continuous_manual_guidance_or_rescue))


@dataclass(frozen=True)
class Cohort:
    site: str
    independently_controlled_home: str
    family: str
    mode: str
    start: date
    occupied_us_paid: bool
    safe_authorized_and_original_scope_verified: bool
    appointments: tuple[Appointment,...]
    agreed_elapsed_limit: float = 45
    agreed_active_household_limit: float = 12

    def passes(self, presets=False):
        ids=[a.original_id for a in self.appointments]
        if (not self.site or not self.independently_controlled_home or self.family not in FAMILIES
                or self.mode not in ("machine","guided","staffed") or not self.occupied_us_paid
                or not self.safe_authorized_and_original_scope_verified or self.start.year!=2036
                or (self.start+timedelta(days=89)).year!=2036 or len(ids)<20 or not all(ids)
                or len(ids)!=len(set(ids)) or self.agreed_elapsed_limit<=0
                or self.agreed_active_household_limit<=0):
            return False
        days=[(a.day-self.start).days for a in self.appointments]
        if not all(0<=day<90 for day in days):
            return False
        valid=[a for a in self.appointments if a.passes(self.mode)
               and 0<=a.elapsed_minutes<=self.agreed_elapsed_limit
               and 0<=a.active_household_minutes<=min(a.elapsed_minutes,self.agreed_active_household_limit)]
        blocks={(a.day-self.start).days//30 for a in valid}
        if len(blocks)!=3 or 100*len(valid)<85*len(ids):
            return False
        if not presets:
            return True
        repeat=defaultdict(set)
        for a in valid:
            if a.approved_preset:
                repeat[a.user,a.approved_preset].add(a.day)
        return any(len(dates)>=3 for dates in repeat.values())


def pairs(cohorts, family, mode="machine", presets=False):
    selected=[c for c in cohorts if c.family==family and c.mode==mode]
    keys=[(c.site,c.start) for c in selected]
    if len(set(keys))!=len(keys):
        return ()
    sites=[c for c in selected if c.passes(presets)]
    return tuple((a,b) for a,b in combinations(sites,2) if a.site!=b.site and a.start==b.start
                 and a.independently_controlled_home!=b.independently_controlled_home
                 and a.agreed_elapsed_limit==b.agreed_elapsed_limit
                 and a.agreed_active_household_limit==b.agreed_active_household_limit
                 and {r.original_id for r in a.appointments}.isdisjoint(r.original_id for r in b.appointments))


def same_pair_across(cohorts,families,mode="machine"):
    branches=[]
    for f in families:
        branches.append({(a.start,tuple(sorted((a.site,b.site)))) for a,b in pairs(cohorts,f,mode)})
    return bool(branches and set.intersection(*branches))


def diffusion(cohorts,occupied,accepted_repeat_homes,sample_verified):
    return (bool(pairs(cohorts,"finish")) and sample_verified
            and 0 < occupied and 0 <= accepted_repeat_homes <= occupied and 100*accepted_repeat_homes>=occupied)


def fixture(site,family,accepted=18,mode="machine",preset=False):
    start=date(2036,4,1)
    original=[]
    for i in range(20):
        day=start+timedelta(days=4*i)
        original.append(Appointment(f"{site}-{family}-{mode}-{i}",day,f"user-{(i//3)%4}",True,i<accepted,
                                    True,True,mode!="machine","personal" if preset and i<3 else ""))
    return Cohort(site,f"operator-{site}",family,mode,start,True,True,tuple(original))


def self_test():
    a,b=fixture("A","finish",17,preset=True),fixture("B","finish",17,preset=True)
    assert pairs((a,b),"finish",presets=True)
    assert not pairs((a,fixture("B","finish",16)),"finish")
    late=replace(b.appointments[0],active_household_minutes=13)
    assert not pairs((a,replace(b,appointments=(late,*b.appointments[1:]))),"finish")
    assert not pairs((a,replace(b,independently_controlled_home=a.independently_controlled_home)),"finish")
    assert not pairs((a,replace(b,safe_authorized_and_original_scope_verified=False)),"finish")
    guided=tuple(replace(x,continuous_manual_guidance_or_rescue=True) for x in b.appointments)
    assert not pairs((a,replace(b,appointments=guided)),"finish")
    pair=tuple(fixture(s,f,18,preset=True) for f in BASE for s in ("A","B"))
    assert same_pair_across(pair,BASE)
    nonmatching=tuple(c for c in pair if c.family!="shorten")+(fixture("C","shorten"),fixture("D","shorten"))
    assert all(pairs(nonmatching,f) for f in BASE)
    assert not same_pair_across(nonmatching,BASE)
    assert diffusion(pair,146_000_000,1_460_000,True)
    assert not diffusion(pair,146_000_000,1_459_999,True)


if __name__=="__main__":
    self_test()
