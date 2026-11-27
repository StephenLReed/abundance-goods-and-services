"""Audit access and ordinary repeat use before assessing each amateur service outcome."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction

FAMILIES = frozenset({"video","coaching","balls","stringing","caddie"})


@dataclass(frozen=True)
class Venue:
    original_id: str
    operator: str
    region: str
    all_in_usd: Fraction
    local_75pct_or_independent_frozen_public_price_benchmark_usd: Fraction | None
    ordinary_amateur_access_independently_verified: bool

    def qualifies(self):
        return (self.ordinary_amateur_access_independently_verified
                and (self.all_in_usd == 0 or
                     (self.local_75pct_or_independent_frozen_public_price_benchmark_usd is not None
                      and 0 < self.all_in_usd <= self.local_75pct_or_independent_frozen_public_price_benchmark_usd)))


@dataclass(frozen=True)
class VenueBlock:
    site: str
    block: int
    original_attempts: int
    qualified: int
    original_distinct_offered_users: frozenset[str]
    original_users_who_chose: frozenset[str]


@dataclass(frozen=True)
class OrdinaryProof:
    two_prospective_six_week_blocks_and_roster_verified: bool
    independently_verified_paid_and_repeat_frames: bool
    use_per_operator: dict[str,frozenset[str]]
    original_users_sampled_for_real_second_opportunity: frozenset[str]
    verified_repeat_users: frozenset[str]
    video_or_coaching_original_four_sessions_per_repeat: bool


@dataclass(frozen=True)
class CoachingEvidence:
    same_clips_generic_and_staffed_three_arm_randomized: bool
    equally_timed_contact_tasks_and_preregistered_outcomes: bool
    held_out_masked_outcomes_after_full_week_without_guidance: bool
    adjusted_one_sided_lower_machine_vs_generic: Fraction | None
    machine_vs_generic_point_baseline_sd: Fraction
    actual_staffed_contrast_original_and_reported: bool

    def qualifies(self):
        lower = self.adjusted_one_sided_lower_machine_vs_generic
        if lower is not None and lower>self.machine_vs_generic_point_baseline_sd:
            raise ValueError("The reported lower bound exceeds the point estimate.")
        return (self.same_clips_generic_and_staffed_three_arm_randomized and self.equally_timed_contact_tasks_and_preregistered_outcomes
                and self.held_out_masked_outcomes_after_full_week_without_guidance and self.actual_staffed_contrast_original_and_reported
                and lower is not None and lower>0 and self.machine_vs_generic_point_baseline_sd>=Fraction(3,10))


def ratio90(successes, original):
    return original > 0 and successes*10>=original*9


def ordinary(family, venues, blocks, proof):
    if family not in FAMILIES:
        raise ValueError("Assess one declared original service family.")
    venues,blocks = list(venues),list(blocks)
    by_site = {v.original_id:v for v in venues}
    by_cell = {(r.site,r.block):r for r in blocks}
    if (len(by_site)!=len(venues) or len(by_cell)!=len(blocks)
            or any(not v.original_id or not v.operator or not v.region for v in venues)
            or any(b.site not in by_site or b.block not in (1,2)
                   or not 0<=b.qualified<=b.original_attempts
                   or not b.original_users_who_chose<=b.original_distinct_offered_users for b in blocks)
            or not proof.verified_repeat_users<=proof.original_users_sampled_for_real_second_opportunity):
        raise ValueError("Reconcile original identities, offered audiences, chosen service and acceptance.")
    operators = {v.operator for v in venues}
    repeat_n = len(proof.original_users_sampled_for_real_second_opportunity)
    scope = (proof.two_prospective_six_week_blocks_and_roster_verified and proof.independently_verified_paid_and_repeat_frames
             and len(venues)>=12 and len({v.region for v in venues})>=3
             and sum(sum(v.operator==op for v in venues)>=5 for op in operators)>=2
             and set(proof.use_per_operator)==operators
             and all(len(group)>=100 for group in proof.use_per_operator.values())
             and len(set().union(*proof.use_per_operator.values()))>=1000
             and repeat_n>0 and len(proof.verified_repeat_users)*4>=repeat_n
             and (family not in {"video","coaching"} or proof.video_or_coaching_original_four_sessions_per_repeat)
             and all(v.qualifies() for v in venues) and set(by_cell)=={(s,b) for s in by_site for b in (1,2)})
    if not scope:
        return False
    for block in (1,2):
        rows=[r for r in blocks if r.block==block]
        eligible=set().union(*(r.original_distinct_offered_users for r in rows))
        participants=set().union(*(r.original_users_who_chose for r in rows))
        if not eligible or len(participants)*10<len(eligible):
            return False
        if any(r.original_attempts<10 or (family!="coaching" and not ratio90(r.qualified,r.original_attempts)) for r in rows):
            return False
        for operator in operators:
            audited=[r for r in rows if by_site[r.site].operator==operator]
            n, successes=sum(r.original_attempts for r in audited),sum(r.qualified for r in audited)
            if n<100 or (family!="coaching" and not ratio90(successes,n)):
                return False
    return True


def video_session(*, original_strokes, correct_stroke_labels, total_labels, seconds_from_scheduled_end, matched_independent_review):
    if not 0<=correct_stroke_labels<=min(original_strokes,total_labels):
        raise ValueError("Invalid synchronized stroke and label counts.")
    return (matched_independent_review and ratio90(correct_stroke_labels,original_strokes)
            and ratio90(correct_stroke_labels,total_labels) and seconds_from_scheduled_end is not None
            and 0<=seconds_from_scheduled_end<=300)


def ball_round(*, accepted_returns, original_balls, seconds, safe_authorized_paused_round_without_manual_recovery):
    if not 0<=accepted_returns<=original_balls:
        raise ValueError("Original placed balls are the denominator.")
    return (safe_authorized_paused_round_without_manual_recovery and ratio90(accepted_returns,original_balls)
            and seconds is not None and 0<=seconds<=120)


@dataclass(frozen=True)
class RacketJob:
    timestamp_receipt: datetime
    timestamp_finished_handoff: datetime
    original_same_frame_string_pattern_and_independent_integrity_verified: bool
    original_automation_all_physical_job_steps: bool

    def qualifies(self):
        return (self.original_same_frame_string_pattern_and_independent_integrity_verified
                and self.original_automation_all_physical_job_steps
                and timedelta(0)<=self.timestamp_finished_handoff-self.timestamp_receipt<=timedelta(minutes=30))

    def between_sets(self, final_point, request, new_first_serve, normal_pause_verified):
        return (self.qualifies() and normal_pause_verified and timedelta(0)<new_first_serve-final_point<=timedelta(seconds=120)
                and final_point<=min(request,self.timestamp_receipt)
                and request<=self.timestamp_finished_handoff<new_first_serve)


def practice_round(*, approved_bag_kg, approved_course_distance, distance_carried_without_steering,
                   valid_original_directional_reads, original_designated_reads, authorized_real_18_hole_round):
    if not 0<=distance_carried_without_steering<=approved_course_distance or not 0<=valid_original_directional_reads<=original_designated_reads:
        raise ValueError("Keep the approved route and original sampled reads.")
    return (authorized_real_18_hole_round and 10<=approved_bag_kg<=15 and approved_course_distance>0
            and ratio90(distance_carried_without_steering,approved_course_distance) and original_designated_reads>=4
            and ratio90(valid_original_directional_reads,original_designated_reads))


@dataclass(frozen=True)
class SeasonHistoryReview:
    same_original_video_and_coaching_cohort_with_full_season_verified: bool
    original_authorized_sessions: int
    timely_qualifying_sessions: int
    observed_reuse_of_earlier_clips_and_withdrawals_honored: bool

    def qualifies(self):
        if not 0<=self.timely_qualifying_sessions<=self.original_authorized_sessions:
            raise ValueError("Preserve the original authorized session denominator.")
        return (self.same_original_video_and_coaching_cohort_with_full_season_verified
                and self.observed_reuse_of_earlier_clips_and_withdrawals_honored
                and ratio90(self.timely_qualifying_sessions,self.original_authorized_sessions))


@dataclass(frozen=True)
class BetweenSetsReview:
    original_received_by_operator_block: dict[tuple[str,int],int]
    accepted_same_frame_by_operator_block: dict[tuple[str,int],int]
    independently_linked_original_jobs_pause_and_frame_verified: bool

    def qualifies(self):
        originals, completed = self.original_received_by_operator_block,self.accepted_same_frame_by_operator_block
        ops={operator for operator,_ in originals}
        if set(completed)-set(originals) or any(not 0<=count<=originals[k] for k,count in completed.items()):
            raise ValueError("Reconcile qualified completions to each original operator-period.")
        return (self.independently_linked_original_jobs_pause_and_frame_verified and len(ops)>=2
                and set(originals)=={(operator,b) for operator in ops for b in (1,2)}
                and all(count>=100 and ratio90(completed.get(k,0),count) for k,count in originals.items()))


def ecosystem(evidence, *, coaching=None, history=None, set_break=None,
              measured_representative_venue_reach=None, independently_matched_hybrid_families=()):
    if set(evidence)-FAMILIES:
        raise ValueError("Report only original service families.")
    results = {f:ordinary(f,*evidence[f]) if f in evidence else False for f in sorted(FAMILIES)}
    results["coaching"] = bool(results["coaching"] and coaching and coaching.qualifies())
    verified_video_coaching = results["video"] and results["coaching"]
    full = all(results.values())
    season = bool(verified_video_coaching and history and history.qualifies())
    rapid = bool(results["stringing"] and set_break and set_break.qualifies())
    reach = (full and measured_representative_venue_reach is not None
             and set(measured_representative_venue_reach)==FAMILIES
             and all(Fraction(1,10)<=share<=1 for share in measured_representative_venue_reach.values()))
    alternative = (not full and results["video"]
                   and len(set(independently_matched_hybrid_families)&(FAMILIES-{"video"}))>=2)
    return dict(families=results,video_and_coaching=verified_video_coaching,full_five=full,season_history=season,
                same_frame_between_sets=rapid,full_with_both_extensions=full and season and rapid,
                wider_reach=reach,ordered_hybrid=alternative)
