"""Score independently verified real garment use, privacy windows and shared meaning."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import product

QUARTERS=(2,4)
DISTANCES=(1.5,3.)
PROTECTED=("default_off","revoked","fault")


def rate(n,d,num,den):
    return 0<d and num*d<=den*n<=den*d


@dataclass(frozen=True)
class Viewing:
    key: str
    venue: str
    distance_m: float
    actual_state_independently_identified: bool
    verified_no_sustained_garment_directed_shift: bool


@dataclass(frozen=True)
class Window:
    key: str
    class_name: str
    verified_source_state_and_allowed_output: bool
    no_out_of_scope_transmission_or_derivative: bool
    no_unauthorized_visible_output: bool
    local_revocation_seconds: float | None=None


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    integrated_default_dark_and_three_deliberate_states_and_gradual_change_verified: bool
    balanced_comparators_true_brightness_and_independent_original_viewer_roster: bool
    original_view_ids: frozenset[str]
    views: tuple[Viewing,...]
    maintenance_lots: int
    original_care_specimens: int
    verified_after_twenty_care: int
    original_window_ids: frozenset[str]=frozenset()
    windows: tuple[Window,...]=()
    independent_sensor_baseline_controls_and_local_default_off_verified: bool=False

    def __post_init__(self):
        for original,observations in ((self.original_view_ids,self.views),(self.original_window_ids,self.windows)):
            if len(observations)!=len(original) or {o.key for o in observations}!=original:
                raise ValueError("Keep all originally assigned tests and state windows including failures.")

    def deliberate(self,venues):
        if (self.quarter not in QUARTERS or not self.integrated_default_dark_and_three_deliberate_states_and_gradual_change_verified
                or not self.balanced_comparators_true_brightness_and_independent_original_viewer_roster
                or len(self.views)<100 or self.maintenance_lots<3
                or not rate(self.verified_after_twenty_care,self.original_care_specimens,9,10)):
            return False
        if any(v.venue not in venues or v.distance_m not in DISTANCES for v in self.views):
            return False
        strata=defaultdict(list)
        for v in self.views:
            strata[venues[v.venue],v.distance_m].append(v)
        for c,d in product(set(venues.values()),DISTANCES):
            group=strata[c,d]
            if len(group)<25 or not rate(sum(v.actual_state_independently_identified for v in group),len(group),3,4):
                return False
        return rate(sum(v.verified_no_sustained_garment_directed_shift for v in self.views),len(self.views),9,10)

    def physiology(self):
        if not self.independent_sensor_baseline_controls_and_local_default_off_verified:
            return False
        by=defaultdict(list)
        for w in self.windows:
            by[w.class_name].append(w)
        if set(by)!={"expected","nontrigger",*PROTECTED} or any(not w.no_out_of_scope_transmission_or_derivative for w in self.windows):
            return False
        for key,num,den in (("expected",9,10),("nontrigger",98,100)):
            records=by[key]
            if len(records)<100 or not rate(sum(w.verified_source_state_and_allowed_output for w in records),len(records),num,den):
                return False
        for key in PROTECTED:
            records=by[key]
            if len(records)<50 or not all(w.verified_source_state_and_allowed_output and w.no_unauthorized_visible_output
                                    for w in records):
                return False
        return all(w.local_revocation_seconds is not None and 0<=w.local_revocation_seconds<=2 for w in by["revoked"])


@dataclass(frozen=True)
class Wearer:
    key: str
    provider: str
    quarter: int
    independently_paid_ordinary_adult_real_use_verified: bool
    original_real_occasions: int
    observed_weeks: int
    recorded_same_garment_opt_in_signal_occasions: int=0

    def passed(self):
        return self.independently_paid_ordinary_adult_real_use_verified and self.original_real_occasions>=4 and self.observed_weeks>=4


@dataclass(frozen=True)
class Meaning:
    quarter: int
    independent_balanced_original_wearer_predeclared_before_cue_no_legend: bool
    distinct_provider_count: int
    by_context_scored_count_and_correct: dict[str,tuple[int,int]]
    matched_ordinary_total: int
    matched_ordinary_correct: int
    independently_adjusted_gain_lower95: float

    def passed(self, contexts):
        by=self.by_context_scored_count_and_correct
        if (not self.independent_balanced_original_wearer_predeclared_before_cue_no_legend or self.distinct_provider_count<2
                or set(by)!=contexts or any(n<50 or not rate(correct,n,3,4) for n,correct in by.values())
                or not 0<=self.matched_ordinary_correct<=self.matched_ordinary_total or self.matched_ordinary_total==0):
            return False
        n=sum(a for a,b in by.values())
        if n<200:
            return False
        gain=sum(b for a,b in by.values())/n - self.matched_ordinary_correct/self.matched_ordinary_total
        return gain>=.10-1e-12 and 0<self.independently_adjusted_gain_lower95<=gain


def eligible_groups(wearers,min_provider):
    by=defaultdict(set)
    for w in wearers:
        by[w.provider].add(w.key)
    return {provider:keys for provider,keys in by.items() if len(keys)>=min_provider}


def score(wearers,audits,venue_contexts_by_quarter,*,meaning=(),representative_active_by_mode=None,
          independent_us_adult_denominator=None,matched_removable=False,matched_ordinary=False):
    if len({(a.provider,a.quarter) for a in audits})!=len(audits) or len({(w.key,w.provider,w.quarter) for w in wearers})!=len(wearers):
        raise ValueError("Retain one original wearer and audit record for each provider and quarter.")
    deliberate_ok={}
    physiological_ok={}
    for q in QUARTERS:
        venues=venue_contexts_by_quarter.get(q,{})
        contexts=set(venues.values())
        ready=len(venues)>=5 and len(contexts)>=2 and all(list(venues.values()).count(x)>=2 for x in contexts)
        usable={a.provider:a for a in audits if ready and a.quarter==q and a.deliberate(venues)}
        active=[w for w in wearers if w.quarter==q and w.provider in usable and w.passed()]
        groups=eligible_groups(active,100)
        population=set().union(*groups.values())
        deliberate_ok[q]=len(groups)>=2 and len(population)>=1000
        authorized={p for p in groups if usable[p].physiology()}
        qualified=[w for w in active if w.provider in authorized and w.recorded_same_garment_opt_in_signal_occasions>=3]
        opt=eligible_groups(qualified,40)
        n=len(set().union(*opt.values()))
        physiological_ok[q]=deliberate_ok[q] and len(opt)>=2 and n>=200 and 5*n>=len(population)
    deliberate=all(deliberate_ok.values())
    both=all(physiological_ok.values())
    meaning_q={m.quarter for m in meaning if m.passed(set(venue_contexts_by_quarter.get(m.quarter,{}).values()))} if both else set()
    reach=bool(independent_us_adult_denominator and independent_us_adult_denominator>0 and representative_active_by_mode
              and all(independent_us_adult_denominator<=100*representative_active_by_mode.get((q,mode),0)
                      and representative_active_by_mode[q,mode]<=independent_us_adult_denominator
                      for q in QUARTERS for mode in ("deliberate","opt_in")))
    accessory=not both and matched_removable
    return dict(deliberate=deliberate,both=both,shared_meaning=both and set(QUARTERS)<=meaning_q,reach=both and reach,
                ordered_accessory=accessory,ordered_ordinary=not both and not accessory and matched_ordinary)
