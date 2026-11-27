"""Score original paid landscape episodes and independently tracked health outcomes."""

from collections import defaultdict
from dataclasses import dataclass

QUARTERS=(2,4)
FAMILIES=("seasonal","gathering")


def minimum(correct,total,num=9,den=10):
    return 0<total and num*total<=den*correct<=den*total


@dataclass(frozen=True)
class Plant:
    key: str
    group: str
    original_prespecified_horizons_and_return_stock_location_verified: bool
    healthy_at_first_followup: bool
    healthy_at_second_or_registered_short_annual_horizon: bool

    def passed(self,late):
        return self.original_prespecified_horizons_and_return_stock_location_verified and (
            self.healthy_at_second_or_registered_short_annual_horizon if late else self.healthy_at_first_followup)


@dataclass(frozen=True)
class Episode:
    key: str
    site: str
    role: str
    frozen_evening_open_to_morning_h: float
    final_layout_notice_h: float
    independently_verified_physical_scope_area_safety_restore_and_timing: bool
    proportion_of_original_planted_area_changed: float
    live_credited_placements: int
    live_placements_healthy_at_handoff: int
    original_followup_plants: tuple[Plant,...]
    in_ground_geometry_and_full_original_thresholds_verified: bool=False
    independent_nonteleoperated_placements: int=0
    total_active_overnight_human_minutes: float=0
    actual_identity_and_next_season_retained_woody_plant_verified: bool=False
    minimum_verified_caliper_cm: float=0

    def passed(self,mode):
        if (self.role not in FAMILIES or not 0<self.frozen_evening_open_to_morning_h<=12
                or self.role=="gathering" and not 0<=self.final_layout_notice_h<=6
                or not self.independently_verified_physical_scope_area_safety_restore_and_timing
                or not .20<=self.proportion_of_original_planted_area_changed<=1 or self.live_credited_placements<12
                or not minimum(self.live_placements_healthy_at_handoff,self.live_credited_placements,4,5)):
            return False
        plants=self.original_followup_plants
        if len({p.key for p in plants})!=len(plants) or any(
                not minimum(sum(p.passed(late) for p in plants),len(plants)) for late in (False,True)):
            return False
        if mode in ("soil","both","woody") and not self.in_ground_geometry_and_full_original_thresholds_verified:
            return False
        if mode in ("autonomous","both") and (not minimum(self.independent_nonteleoperated_placements,self.live_credited_placements)
                                               or not 0<=self.total_active_overnight_human_minutes<=15):
            return False
        return mode!="woody" or (self.actual_identity_and_next_season_retained_woody_plant_verified
                                  and self.minimum_verified_caliper_cm>=6)


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    mode: str
    original_ids: frozenset[str]
    episodes: tuple[Episode,...]
    independent_regular_paid_weather_scope_health_controls_and_original_completeness: bool
    matched_cluster_lower95_by_plant_class: dict[str,float]

    def __post_init__(self):
        if len(self.episodes)!=len(self.original_ids) or {e.key for e in self.episodes}!=self.original_ids:
            raise ValueError("Retain original weather cancellations and other failed jobs.")

    def passed(self):
        jobs=self.episodes
        if (self.quarter not in QUARTERS or self.mode not in ("core","soil","autonomous","both","woody")
                or not self.independent_regular_paid_weather_scope_health_controls_and_original_completeness
                or len(jobs)<200 or len({e.site for e in jobs})<50):
            return False
        for f in FAMILIES:
            rows=[e for e in jobs if e.role==f]
            if len(rows)<60 or not minimum(sum(e.passed(self.mode) for e in rows),len(rows)):
                return False
        all_plants=defaultdict(list)
        for ep in jobs:
            for p in ep.original_followup_plants:
                all_plants[p.group].append(p)
        return (minimum(sum(e.passed(self.mode) for e in jobs),len(jobs)) and bool(all_plants)
                and set(all_plants)<=self.matched_cluster_lower95_by_plant_class.keys()
                and all(-.05<self.matched_cluster_lower95_by_plant_class[g]<=1
                        and all(minimum(sum(p.passed(late) for p in plants),len(plants)) for late in (False,True))
                        for g,plants in all_plants.items()))


@dataclass(frozen=True)
class Site:
    key: str
    provider: str
    quarter: int
    independently_paid_eligible_occupied_us_home_or_normal_community_site: bool
    originally_observed_weeks: int
    independently_credited_original_nights_by_mode: dict[str,int]

    def passed(self,mode):
        return (self.independently_paid_eligible_occupied_us_home_or_normal_community_site
                and self.originally_observed_weeks>=6 and self.independently_credited_original_nights_by_mode.get(mode,0)>=2)


def score(sites,audits,*,independent_us_home_denominator=None,verified_household_representative_counts=None,
          matched_earlier_live_placement=False,matched_fixed=False,matched_overnight_with_human_work=False):
    if (len({(a.provider,a.quarter,a.mode) for a in audits})!=len(audits)
            or len({(s.key,s.provider,s.quarter) for s in sites})!=len(sites)):
        raise ValueError("Keep independently registered scope per provider and each original site once.")
    valid={(a.provider,a.quarter,a.mode) for a in audits if a.passed()}

    def qualifier(mode):
        for q in QUARTERS:
            by=defaultdict(set)
            for s in sites:
                if s.quarter==q and s.passed(mode) and (s.provider,q,mode) in valid:
                    by[s.provider].add(s.key)
            qualified=[v for v in by.values() if len(v)>=100]
            if len(qualified)<2 or len(set().union(*qualified))<1000:
                return False
        return True

    core=qualifier("core")
    soil=core and qualifier("soil")
    auto=core and qualifier("autonomous")
    reach=bool(core and independent_us_home_denominator and independent_us_home_denominator>0
               and verified_household_representative_counts and all(
                   independent_us_home_denominator<=100*verified_household_representative_counts.get(q,0)
                   and verified_household_representative_counts[q]<=independent_us_home_denominator for q in QUARTERS))
    earlier=not core and matched_earlier_live_placement
    return dict(core=core,soil=soil,autonomous=auto,both=soil and auto and qualifier("both"),
                woody=soil and qualifier("woody"),reach=reach,ordered_earlier=earlier,
                ordered_fixed=not core and not earlier and matched_fixed,
                ordered_staffed_overnight=core and not auto and matched_overnight_with_human_work)
