"""Audit independently observed empty-enclosure air and ordinary request records."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta

CUTOFF=date(2036,9,30)


@dataclass(frozen=True)
class AirTest:
    common_reference_and_calibration_verified: bool
    independent_approved_cycle: bool
    empty_enclosure: bool
    warm_minutes: float
    dry_warm_limit: float
    target_c: float
    max_abs_from_humid_target_c: float
    minimum_c_in_stable_zone: float
    minimum_rh: float
    maximum_rh: float
    held_contiguous_at_all_points_minutes: float

    def passes(self,mode):
        if (not self.common_reference_and_calibration_verified or not self.independent_approved_cycle
                or not self.empty_enclosure or self.held_contiguous_at_all_points_minutes<10
                or not 0<=self.minimum_rh<=self.maximum_rh<=100):
            return False
        if mode=="humid":
            return 40<=self.target_c<=45 and 0<=self.max_abs_from_humid_target_c<=2 and (
                0<=self.warm_minutes<=15 and self.minimum_rh>=80)
        return (mode=="dry" and 0<=self.warm_minutes<=self.dry_warm_limit
                and self.minimum_c_in_stable_zone>=70 and self.minimum_rh>=10 and self.maximum_rh<=25)


@dataclass(frozen=True)
class Request:
    id: str
    day: date
    eligible_and_original: bool
    completed_in_scope: bool


@dataclass(frozen=True)
class Home:
    id: str
    supplier: str
    start: date
    mode: str
    occupied_and_early_enrollment_verified: bool
    safety_egress_stop_and_outlet_verified: bool
    enclosure_and_moisture_recovery_verified: bool
    usable_shower_after_recovery_verified: bool
    old_shell_retained_without_wall_opening: bool
    both_switch_directions_recovery_verified: bool
    humid_test: AirTest
    dry_test: AirTest
    original_requests: tuple[Request,...]

    def qualifies(self,kind):
        end=self.start+timedelta(days=89)
        ids=[r.id for r in self.original_requests]
        if (not self.id or not self.supplier or not self.occupied_and_early_enrollment_verified
                or self.start.year!=2036 or end>CUTOFF or not self.safety_egress_stop_and_outlet_verified
                or not self.enclosure_and_moisture_recovery_verified or not self.usable_shower_after_recovery_verified
                or not all(ids) or len(ids)!=len(set(ids))
                or not all(self.start<=r.day<=end for r in self.original_requests)):
            return False
        original=[r for r in self.original_requests if r.eligible_and_original][:10]
        complete=[r for r in original if r.completed_in_scope]
        by_block=Counter((r.day-self.start).days//30 for r in complete)
        if len(original)<10 or len(complete)<9 or not all(by_block[i]>=2 for i in range(3)):
            return False
        if kind=="separate_dry":
            return self.mode=="separate_dry" and self.dry_test.passes("dry")
        if kind=="separate_humid":
            return self.mode=="separate_humid" and self.humid_test.passes("humid")
        if self.mode!="integrated_shower" or not self.humid_test.passes("humid"):
            return False
        if kind=="retrofit":
            return self.old_shell_retained_without_wall_opening
        if kind=="dual":
            return self.dry_test.passes("dry") and self.both_switch_directions_recovery_verified
        return kind=="humid"


def qualifying_cohort(homes,kind):
    ids=[x.id for x in homes]
    if not 20<=len(homes)<=30 or len(ids)!=len(set(ids)):
        return ()
    accepted=defaultdict(list)
    for h in homes:
        if h.qualifies(kind):
            accepted[h.supplier].append(h.id)
    threshold=5 if kind=="retrofit" else 10
    humid_ready=Counter(h.supplier for h in homes if h.qualifies("humid")) if kind=="retrofit" else None
    groups=[ids for supplier,ids in accepted.items()
            if len(ids)>=threshold and (humid_ready is None or humid_ready[supplier]>=10)]
    return tuple(x for ids in groups for x in ids) if len(groups)>=2 else ()


def fixture(owner,index,humid=True,dry=False,retrofit=False,visits=10,mode="integrated_shower"):
    begin=date(2036,6,1)
    stem=f"{owner}-{index}"
    humid_check=AirTest(True,True,True,13,0,43,1.2,41.8,84,90,11 if humid else 7)
    dry_check=AirTest(True,True,True,31,40,0,0,72,12,21,11 if dry else 6)
    dated=tuple(Request(f"{stem}-request-{i}",begin+timedelta(days=i*9),True,i<visits) for i in range(10))
    return Home(stem,owner,begin,mode,True,True,True,True,retrofit,dry,humid_check,dry_check,dated)


def self_test():
    homes=tuple(fixture(s,i,True,True,True) for s in ("a","b") for i in range(10))
    assert len(qualifying_cohort(homes,"dual"))==20
    individual=homes[-1]
    assert not qualifying_cohort((*homes[:-1],replace(individual,both_switch_directions_recovery_verified=False)),"dual")
    assert not qualifying_cohort((*homes[:-1],replace(individual,enclosure_and_moisture_recovery_verified=False)),"humid")
    assert not qualifying_cohort((*homes[:-1],fixture("b",9,visits=8)),"humid")
    b=replace(individual,humid_test=replace(individual.humid_test,minimum_rh=79.9))
    assert not qualifying_cohort((*homes[:-1],b),"humid")
    assert not qualifying_cohort((*homes[:-1],replace(individual,supplier="a")),"humid")
    assert not qualifying_cohort(homes[:17],"retrofit")


if __name__=="__main__":
    self_test()
