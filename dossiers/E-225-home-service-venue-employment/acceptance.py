"""Resolve paid venue and total human work on fixed service lanes and years."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import product

LANES={"clinic","salon","bank","repair"}
YEARS={2035,2036}


@dataclass(frozen=True)
class Baseline:
    lane: str
    frozen_2025_actual_venues: int
    frozen_2025_paid_venue_hours: Fraction
    frozen_2025_total_equivalent_paid_human_hours: Fraction
    frozen_2025_completion_rate: Fraction

    def valid(self):
        return (self.frozen_2025_actual_venues>0 and self.frozen_2025_paid_venue_hours>0
                and self.frozen_2025_total_equivalent_paid_human_hours>=self.frozen_2025_paid_venue_hours
                and 0<self.frozen_2025_completion_rate<=1)


@dataclass(frozen=True)
class Result:
    lane: str
    year: int
    same_independently_audited_original_frame: bool
    venue_hours: Fraction
    all_human_hours: Fraction
    active_venues: int
    attributable_fraction_of_venue_losses: Fraction | None
    attributable_fraction_of_all_human_losses: Fraction | None
    actual_eligible_continuing_demand_including_unmet: int
    continuing_demand_completions: int
    those_completed_fully_unattended: int
    those_completed_with_paid_humans: int
    those_completed_at_home_or_digitally: int
    independent_quality_wait_safety_and_inclusive_access_preserved: bool
    credible_demand_and_case_mix_counterfactual: bool

    def __post_init__(self):
        n=self.continuing_demand_completions
        if (not 0<=n<=self.actual_eligible_continuing_demand_including_unmet
                or not 0<=self.those_completed_fully_unattended+self.those_completed_with_paid_humans<=n
                or min(self.those_completed_fully_unattended,self.those_completed_with_paid_humans,self.those_completed_at_home_or_digitally)<0
                or self.those_completed_at_home_or_digitally>n
                or not 0<=self.venue_hours<=self.all_human_hours or self.active_venues<0):
            raise ValueError("Preserve original paid hours, unmet requests and actual episode denominators.")
        if any(v is not None and not 0<=v<=1 for v in (
            self.attributable_fraction_of_venue_losses,self.attributable_fraction_of_all_human_losses)):
            raise ValueError("Require fractions for independently attributed losses.")

    def accepted(self,b):
        return (self.same_independently_audited_original_frame and self.independent_quality_wait_safety_and_inclusive_access_preserved
                and self.actual_eligible_continuing_demand_including_unmet>0
                and Fraction(self.continuing_demand_completions,self.actual_eligible_continuing_demand_including_unmet)>=Fraction(9,10)*b.frozen_2025_completion_rate)

    def sharp(self,b):
        return (self.accepted(b) and self.credible_demand_and_case_mix_counterfactual
                and 4*self.venue_hours<=3*b.frozen_2025_paid_venue_hours
                and self.attributable_fraction_of_venue_losses is not None
                and self.attributable_fraction_of_venue_losses>=Fraction(1,2))

    def all_paid(self,b):
        return (self.sharp(b) and 4*self.all_human_hours<=3*b.frozen_2025_total_equivalent_paid_human_hours
                and self.attributable_fraction_of_all_human_losses is not None
                and self.attributable_fraction_of_all_human_losses>=Fraction(1,2))

    def near(self,b):
        return (self.sharp(b) and 10*self.active_venues<b.frozen_2025_actual_venues
                and 10*self.venue_hours<b.frozen_2025_paid_venue_hours
                and 10*self.those_completed_fully_unattended>=7*self.actual_eligible_continuing_demand_including_unmet)

    def hybrid(self,b):
        return (self.accepted(b) and 5*self.those_completed_with_paid_humans>=self.continuing_demand_completions
                and 20*self.those_completed_at_home_or_digitally>=self.continuing_demand_completions)


@dataclass(frozen=True)
class Frame:
    identity: str
    original_population: int
    original_national_50_states_and_dc: bool
    verified_metropolitan_scope: bool
    independent_frame_and_demographic_sampling_verified: bool
    baseline: tuple[Baseline,...]
    observed: tuple[Result,...]

    def measures(self):
        base={x.lane:x for x in self.baseline}
        by={(o.lane,o.year):o for o in self.observed}
        if (len(self.baseline)!=4 or set(base)!=LANES or set(by)!=set(product(LANES,YEARS)) or len(self.observed)!=8
                or not all(x.valid() for x in base.values())):
            raise ValueError("Retain the four original 2025 baselines and both 2035–36 outcomes.")
        def score(fn):
            return {k:self.independent_frame_and_demographic_sampling_verified and all(fn(by[k,y],base[k]) for y in YEARS) for k in LANES}
        return dict(sharp=score(Result.sharp),human=score(Result.all_paid),near=score(Result.near),hybrid=score(Result.hybrid))


def assess(national, *, regional=(), original_regional_ids=frozenset()):
    regional=list(regional)
    if not national.original_national_50_states_and_dc or len(regional)!=len(original_regional_ids) or {m.identity for m in regional}!=original_regional_ids:
        raise ValueError("Freeze the original national frame and all prospectively matched metro areas.")
    hits=national.measures()
    all_sharp=all(hits["sharp"].values())
    local=[]
    for m in regional:
        score=m.measures()
        if m.verified_metropolitan_scope and not m.original_national_50_states_and_dc and m.original_population>=500000 and (
           all(x.frozen_2025_actual_venues>=20 for x in m.baseline)) and all(score["sharp"].values()):
            local.append(m.identity)
    return dict(sharp_lanes=hits["sharp"],at_least_one_sharp=any(hits["sharp"].values()),all_four_sharp=all_sharp,
                all_four_equivalent_human=all(hits["human"].values()),near_bank=hits["near"]["bank"],
                near_all_four=all(hits["near"].values()),
                ordered_regional=not all_sharp and bool(local),qualifying_regional_frames=local,
                ordered_hybrid=not all_sharp and all(hits["hybrid"].values()))
