"""Score independent original home measurements without controlling a fixture."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

YEAR = 2036
CUTOFF = date(YEAR,9,30)


@dataclass(frozen=True)
class Episode:
    original_id: str
    day: date
    expected_profile: str
    actual_profile: str
    authorized_mode: str
    physical_body_facing_flow: bool
    seconds_from_readiness: float
    stabilization_seconds: float
    monitored_occupied_after_stabilization: bool
    within_one_degree_time_share: float
    verified_end_condition: bool
    supplied_stop_delay_seconds: float
    measured_safety_and_correct_authority: bool
    non_timer_readiness_verified: bool = False
    observed_early_departure: bool = False
    early_departure_caused_stop: bool = False

    def passes(self, mode):
        return (bool(self.original_id) and self.expected_profile==self.actual_profile
                and self.authorized_mode==mode and self.physical_body_facing_flow
                and 0<=self.seconds_from_readiness<=30 and 0<=self.stabilization_seconds<=30
                and self.monitored_occupied_after_stabilization and .90<=self.within_one_degree_time_share<=1
                and self.verified_end_condition and 0<=self.supplied_stop_delay_seconds<=10
                and self.measured_safety_and_correct_authority)


@dataclass(frozen=True)
class Ineligible:
    original_id: str
    observed_correct_nonaction: bool
    safety_critical_uncommanded_spray: bool


@dataclass(frozen=True)
class Home:
    id: str
    supplier: str
    start: date
    occupied_enrolled_and_original_order_verified: bool
    two_distinct_permitted_profiles: frozenset[str]
    heldout_baseline_stop_and_outlet_protection_verified: bool
    no_critical_spray_in_safety_battery: bool
    observed_offline_automatic_sequence: bool
    opportunities: tuple[Episode,...]
    ineligible: tuple[Ineligible,...]

    def qualifies(self, mode, context=False, network_loss=False):
        end=self.start+timedelta(days=89)
        if (not self.id or not self.supplier or self.start.year!=YEAR or end>CUTOFF
                or not self.occupied_enrolled_and_original_order_verified
                or not self.heldout_baseline_stop_and_outlet_protection_verified
                or not self.no_critical_spray_in_safety_battery or len(self.two_distinct_permitted_profiles)!=2
                or not unique(self.opportunities) or not unique(self.ineligible)
                or any(x.safety_critical_uncommanded_spray for x in self.ineligible)
                or len(self.opportunities)<20 or len(self.ineligible)<20
                or sum(x.observed_correct_nonaction for x in self.ineligible[:20])<19
                or not all(self.start<=e.day<=end for e in self.opportunities)
                or any(e.expected_profile not in self.two_distinct_permitted_profiles for e in self.opportunities)
                or (network_loss and not self.observed_offline_automatic_sequence)):
            return False
        originals=self.opportunities[:20]
        passed=[e for e in originals if e.passes(mode)]
        counts=Counter(e.expected_profile for e in originals)
        by_profile=Counter(e.expected_profile for e in passed)
        per_block=Counter((e.day-self.start).days//30 for e in originals)
        accepted_block=Counter((e.day-self.start).days//30 for e in passed)
        if (len(passed)<18 or not all(counts[p]>=6 and by_profile[p]>=5 for p in self.two_distinct_permitted_profiles)
                or not all(per_block[i]>=5 and accepted_block[i]>=4 for i in range(3))):
            return False
        if context:
            departures=[e for e in originals if e.observed_early_departure]
            return (all(e.non_timer_readiness_verified for e in passed) and bool(departures)
                    and all(e.passes(mode) and e.early_departure_caused_stop for e in departures))
        return True


def unique(events):
    keys=[x.original_id for x in events]
    return all(keys) and len(keys)==len(set(keys))


def cohort(homes, mode="automatic", context=False, network_loss=False):
    sources={x.supplier for x in homes}
    if (mode not in {"automatic","deliberate"} or len(sources)<2 or not 20<=len(homes)<=30
            or len({x.id for x in homes})!=len(homes)):
        return set()
    passed=defaultdict(set)
    for h in homes:
        if h.qualifies(mode,context,network_loss):
            passed[h.supplier].add(h.id)
    qualified=[passed[s] for s in sources if len(passed[s])>=10]
    return set.union(*qualified) if len(qualified)>=2 else set()


def fixture(supplier, index, accepted=19, mode="automatic", context=False, offline=False):
    start=date(YEAR,6,1)
    home=f"{supplier}-home-{index}"
    episodes=tuple(Episode(f"{home}-eligible-{i}",start+timedelta(days=i*4),str(i%2),str(i%2),mode,
                           True,20,24,True,.94 if i<accepted else .89,True,7,True,
                           context,context and i in (0,1),context and i in (0,1)) for i in range(20))
    negative=tuple(Ineligible(f"{home}-blocked-{i}",i<19,False) for i in range(20))
    return Home(home,supplier,start,True,frozenset(("0","1")),True,True,offline,episodes,negative)


def self_test():
    homes=tuple(fixture(n,i,context=True,offline=True) for n in ("A","B") for i in range(10))
    assert len(cohort(homes,context=True,network_loss=True))==20
    assert not cohort((*homes[:-1],replace(homes[-1],observed_offline_automatic_sequence=False)),network_loss=True)
    assert not cohort((*homes[:-1],fixture("B",9,accepted=17)))
    assert not cohort((*homes[:-1],replace(homes[-1],no_critical_spray_in_safety_battery=False)))
    a=homes[0]
    faulty=replace(a.ineligible[-1],safety_critical_uncommanded_spray=True)
    assert not replace(a,ineligible=(*a.ineligible[:-1],faulty)).qualifies("automatic")
    wrong=tuple(replace(e,actual_profile="other") if i<3 else e for i,e in enumerate(a.opportunities))
    assert not replace(a,opportunities=wrong).qualifies("automatic")
    too_soon=replace(a.opportunities[0],seconds_from_readiness=-.01)
    assert not too_soon.passes("automatic")
    assert not replace(a,opportunities=(replace(a.opportunities[0],early_departure_caused_stop=False),
                                        *a.opportunities[1:])).qualifies("automatic",context=True)
    assert not cohort(tuple(fixture("A",i) for i in range(22)))


if __name__=="__main__":
    self_test()
