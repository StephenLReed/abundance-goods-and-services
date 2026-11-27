"""Score signed survey estimates and access checks for travel substitution."""

from dataclasses import dataclass, replace
from math import isfinite

Z95 = 1.6448536269514722
KINDS = frozenset(("goods","services"))
SERVICE_BASKET = frozenset(("primary","dental_sensory","administrative","grooming_pet","instruction","home_maintenance"))
ACCESS_GROUPS = frozenset(("lower_income","rural","disability"))


@dataclass(frozen=True)
class Estimate:
    point: float
    standard_error: float

    def valid(self):
        return isfinite(self.point) and isfinite(self.standard_error) and self.standard_error >= 0

    def lower(self):
        return self.point-Z95*self.standard_error

    def upper(self):
        return self.point+Z95*self.standard_error


@dataclass(frozen=True)
class Access:
    category: str
    group: str
    original_frame_and_outcomes_complete: bool
    completion_vs_baseline: Estimate
    excess_affected_per_100_weeks: Estimate

    def passes(self):
        return (self.original_frame_and_outcomes_complete and self.completion_vs_baseline.valid()
                and self.excess_affected_per_100_weeks.valid() and self.completion_vs_baseline.lower()>=.95
                and self.excess_affected_per_100_weeks.upper()<=1)


@dataclass(frozen=True)
class Travel:
    kind: str
    baseline_per_100_weeks: float
    current_per_100_weeks: float
    reduction_standard_error: float
    machine_share: Estimate
    staffed_share: Estimate
    attribution_verified_and_exclusive: bool
    home_need_share: float

    def decline(self):
        return Estimate(1-self.current_per_100_weeks/self.baseline_per_100_weeks,self.reduction_standard_error)

    def valid(self):
        return (isfinite(self.baseline_per_100_weeks) and self.baseline_per_100_weeks > 0
                and isfinite(self.current_per_100_weeks) and self.current_per_100_weeks >= 0
                and self.decline().valid() and 0<=self.home_need_share<=1)

    def attributable(self, path):
        if path not in ("machine","staffed"):
            return False
        return (self.attribution_verified_and_exclusive and all(x.valid() and 0<=x.point<=1
                for x in (self.machine_share,self.staffed_share))
                and self.machine_share.point+self.staffed_share.point<=1
                and (self.machine_share if path=="machine" else self.staffed_share).lower()>=.50)


@dataclass(frozen=True)
class Year:
    year: int
    standardized_national_probability_frame: bool
    baseline_bridge_recovered_and_signed: bool
    comparable_original_needs_and_stop_purpose: bool
    timely_indicated_clinical_escalation_verified: bool
    documented_staffed_paid_capacity: bool
    travel: tuple[Travel,...]
    access: tuple[Access,...]
    elective_social_share: float


def score(years):
    tiers={"needs":False,"goods_25":False,"services_25":False,"joint_25":False,"joint_50":False,
           "machine":False,"staffed_ordered":False,"near_literal":False}
    if sorted(x.year for x in years)!=[2035,2036]:
        return tiers
    earlier,later=sorted(years,key=lambda row:row.year)
    travel={row.year:{x.kind:x for x in row.travel} for row in years}
    required={(category,"all") for category in KINDS|SERVICE_BASKET}
    required.update((category,group) for category in KINDS for group in ACCESS_GROUPS)
    for y in years:
        rows={(x.category,x.group):x for x in y.access}
        audited_travel=travel[y.year]
        if (not y.standardized_national_probability_frame or not y.baseline_bridge_recovered_and_signed
                or not y.comparable_original_needs_and_stop_purpose
                or not y.timely_indicated_clinical_escalation_verified or set(audited_travel)!=KINDS
                or len(audited_travel)!=len(y.travel) or not all(x.valid() for x in y.travel)
                or not required.issubset(rows) or len(rows)!=len(y.access)
                or not all(x.passes() for x in rows.values())):
            return tiers
    if any(travel[2035][kind].baseline_per_100_weeks!=travel[2036][kind].baseline_per_100_weeks for kind in KINDS):
        return tiers
    tiers["needs"]=True
    for kind in KINDS:
        tiers[f"{kind}_25"]=all(travel[y.year][kind].decline().lower()>=.25 for y in years)
    tiers["joint_25"]=tiers["goods_25"] and tiers["services_25"]
    tiers["joint_50"]=all(x.decline().lower()>=.50 for y in years for x in y.travel)
    tiers["machine"]=tiers["joint_25"] and all(x.attributable("machine") for y in years for x in y.travel)
    tiers["staffed_ordered"]=(tiers["joint_25"] and not tiers["machine"]
                            and all(y.documented_staffed_paid_capacity and all(x.attributable("staffed") for x in y.travel)
                                    for y in (earlier,later)))
    tiers["near_literal"]=(tiers["joint_50"] and .90<=later.elective_social_share<=1
                           and all(x.home_need_share>=.90 for x in later.travel))
    return tiers


def fixture(year, goods, services, se, machine, staffed, home_goods, home_services, social,
            completion, excess, bridge=True):
    rows=tuple(Travel(kind,base,base*(1-decline),se,Estimate(machine,.03),Estimate(staffed,.03),True,home)
               for kind,base,decline,home in (("goods",281,goods,home_goods),("services",62,services,home_services)))
    access=tuple(Access(k,g,True,Estimate(completion-(.009 if g!="all" else 0),.007),
                       Estimate(excess+(.10 if g!="all" else 0),.13))
                 for k in sorted(KINDS|SERVICE_BASKET) for g in ("all",*sorted(ACCESS_GROUPS)))
    return Year(year,True,bridge,True,True,True,rows,access,social)


def self_test():
    earlier,later=(fixture(y,.64,.60,.03,.72,.18,.94,.92,.93,.99,.30) for y in (2035,2036))
    assert score((earlier,later))["near_literal"]
    assert score((earlier,later))["machine"]
    assert not score((earlier,replace(later,baseline_bridge_recovered_and_signed=False)))["goods_25"]
    missing=tuple(x for x in later.access if (x.category,x.group)!=("goods","rural"))
    assert not score((earlier,replace(later,access=missing)))["needs"]
    risky=replace(later.access[-1],excess_affected_per_100_weeks=Estimate(.91,.14))
    assert not score((earlier,replace(later,access=(*later.access[:-1],risky))))["joint_25"]
    overlap=tuple(replace(x,staffed_share=Estimate(.42,.04)) for x in later.travel)
    assert not score((earlier,replace(later,travel=overlap)))["machine"]
    a,b=(fixture(y,.38,.29,.03,.16,.71,.64,.42,.72,.99,.31) for y in (2035,2036))
    assert not score((a,b))["staffed_ordered"]  # Venue decline does not clear its lower bound.
    a,b=(fixture(y,.38,.35,.03,.16,.71,.64,.42,.72,.99,.31) for y in (2035,2036))
    assert score((a,b))["staffed_ordered"]


if __name__=="__main__":
    self_test()
