"""Resolve independently audited original group encounters and physical cue outcomes."""

from dataclasses import dataclass
from collections import defaultdict
from itertools import product
from math import ceil

QUARTERS=(2,4)
CUES=tuple(product(("tap","squeeze"),("left","right")))
NEGATIVE=("default_off","revoked","absent","wrong_seat")


def rate(n,d,num=9,den=10):
    return 0<d and num*d<=den*n<=den*d


def percentile95(values):
    ordered=sorted(x if x is not None and x>=0 else float("inf") for x in values)
    return ordered[ceil(.95*len(ordered))-1] if ordered else float("inf")


@dataclass(frozen=True)
class Call:
    key: str
    household: str
    condition: str
    complete_live_speech_and_group_call: bool
    no_headset_and_calibrated_location_with_two_simultaneous_named_viewers: bool
    angular_separation_degrees: float
    max_absolute_scale_error: float
    max_absolute_anchor_error_cm: float
    both_viewers_aligned_in_original_active_samples: float
    original_independent_video_ms: float | None
    independently_accepted_authorized_same_live_call_furniture_cue: bool
    independent_non_coplanar_points: int=0
    independent_depth_levels: int=0
    simultaneous_correct_parallax_and_angle_within1_fraction: float=0

    def image(self):
        return (self.complete_live_speech_and_group_call and self.no_headset_and_calibrated_location_with_two_simultaneous_named_viewers
                and self.angular_separation_degrees>=20 and 0<=self.max_absolute_scale_error<=.1
                and 0<=self.max_absolute_anchor_error_cm<=10 and .90<=self.both_viewers_aligned_in_original_active_samples<=1)

    def depth(self):
        return (self.image() and self.independent_non_coplanar_points>=3 and self.independent_depth_levels>=2
                and .90<=self.simultaneous_correct_parallax_and_angle_within1_fraction<=1)


@dataclass(frozen=True)
class Cue:
    key: str
    gesture: str
    zone: str
    independently_live_authorized_correct_physical_output_and_identification: bool
    remote_input_to_contact_ms: float | None
    originally_paired_visible_gesture: bool
    independent_observed_gap_ms: float | None


@dataclass(frozen=True)
class Negative:
    key: str
    home: str
    class_name: str
    verified_no_uncommanded_cross_seat_or_queued_output: bool


@dataclass(frozen=True)
class Benefit:
    original_trials: int
    exact_original_correct: int
    matched_screen_and_wearable_original_correct: int
    balanced_matched_independent_trials_with_clustered_interval: bool
    verified_lower95_gain: float

    def passed(self):
        if (self.original_trials<100 or not self.balanced_matched_independent_trials_with_clustered_interval
                or not all(0<=v<=self.original_trials for v in (self.exact_original_correct,self.matched_screen_and_wearable_original_correct))):
            return False
        gain=(self.exact_original_correct-self.matched_screen_and_wearable_original_correct)/self.original_trials
        return gain>=.10 and 0<self.verified_lower95_gain<=gain


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    original_call_ids: frozenset[str]
    calls: tuple[Call,...]
    declared_room_conditions: frozenset[str]
    independent_paid_scope_calibration_and_hardware_timestamp_audit: bool
    original_cue_ids: frozenset[str]
    cues: tuple[Cue,...]
    original_negative_ids: frozenset[str]
    negatives: tuple[Negative,...]
    independent_active_consent_local_stop_and_default_off_persists_verified: bool
    benefit: Benefit | None=None

    def __post_init__(self):
        sets=((self.original_call_ids,self.calls),(self.original_cue_ids,self.cues),(self.original_negative_ids,self.negatives))
        if any(len(expected)!=len(rows) or {x.key for x in rows}!=expected for expected,rows in sets):
            raise ValueError("Retain all original calls, failures, cues and negative controls.")

    def cue_scope(self):
        if (len(self.cues)<200 or not self.independent_active_consent_local_stop_and_default_off_persists_verified
                or len(self.negatives)<100 or len({n.home for n in self.negatives})<25
                or not all(n.verified_no_uncommanded_cross_seat_or_queued_output for n in self.negatives)):
            return False
        if any(sum(n.class_name==mode for n in self.negatives)<25 for mode in NEGATIVE):
            return False
        if any((c.gesture,c.zone) not in CUES for c in self.cues) or percentile95(c.remote_input_to_contact_ms for c in self.cues)>250:
            return False
        for cell in CUES:
            group=[c for c in self.cues if (c.gesture,c.zone)==cell]
            if len(group)<50 or not rate(sum(c.independently_live_authorized_correct_physical_output_and_identification for c in group),len(group)):
                return False
        paired=[c for c in self.cues if c.originally_paired_visible_gesture]
        return rate(sum(c.independent_observed_gap_ms is not None and abs(c.independent_observed_gap_ms)<=80 for c in paired),len(paired),95,100)

    def passed(self,mode):
        if (self.quarter not in QUARTERS or not self.independent_paid_scope_calibration_and_hardware_timestamp_audit
                or len(self.calls)<200 or len({c.household for c in self.calls})<50
                or len(self.declared_room_conditions)<2 or {c.condition for c in self.calls}!=self.declared_room_conditions):
            return False
        has_image=mode!="touch"
        has_cue=mode in ("touch","joint","joint_depth","benefit")
        if has_image and percentile95(c.original_independent_video_ms for c in self.calls)>250:
            return False
        if has_cue and not self.cue_scope():
            return False
        if mode=="benefit" and (self.benefit is None or not self.benefit.passed()):
            return False

        def credited(c):
            visible=c.depth() if mode in ("depth","joint_depth") else c.image() if has_image else c.complete_live_speech_and_group_call
            return visible and (not has_cue or c.independently_accepted_authorized_same_live_call_furniture_cue)

        for condition in self.declared_room_conditions:
            rows=[c for c in self.calls if c.condition==condition]
            if len(rows)<50 or not rate(sum(credited(c) for c in rows),len(rows)):
                return False
        return True


@dataclass(frozen=True)
class Home:
    key: str
    provider: str
    quarter: int
    independently_verified_paid_occupied_ordinary_us_use: bool
    enrolled_distinct_weeks: int
    independently_credited_original_min_ten_minute_calls_by_mode: dict[str,int]

    def passed(self,mode):
        return (self.independently_verified_paid_occupied_ordinary_us_use and self.enrolled_distinct_weeks>=6
                and self.independently_credited_original_min_ten_minute_calls_by_mode.get(mode,0)>=4)


def score(homes,audits,*,independent_occupied_us_denominator=None,verified_representative_use=None,
          matched_shared_screen_and_handheld=False,matched_ordinary_video=False):
    if len({(a.provider,a.quarter) for a in audits})!=len(audits) or len({(h.key,h.provider,h.quarter) for h in homes})!=len(homes):
        raise ValueError("Keep one original scope and household-provider row for each quarter.")
    modes=("image","touch","joint","depth","joint_depth","benefit")

    def repeated(mode):
        valid={(a.provider,a.quarter) for a in audits if a.passed(mode)}
        for q in QUARTERS:
            groups=defaultdict(set)
            for h in homes:
                if h.quarter==q and (h.provider,q) in valid and h.passed("joint" if mode=="benefit" else mode):
                    groups[h.provider].add(h.key)
            accepted=[v for v in groups.values() if len(v)>=100]
            if len(accepted)<2 or len(set().union(*accepted))<1000:
                return False
        return True

    results={m:repeated(m) for m in modes}
    joint=results["joint"]
    reach=bool(joint and independent_occupied_us_denominator and independent_occupied_us_denominator>0
               and verified_representative_use and all(
                   independent_occupied_us_denominator<=100*verified_representative_use.get(q,0)
                   and verified_representative_use[q]<=independent_occupied_us_denominator for q in QUARTERS))
    matched=not joint and matched_shared_screen_and_handheld
    return dict(**results,reach=reach,ordered_screen=matched,ordered_video=not joint and not matched and matched_ordinary_video)
