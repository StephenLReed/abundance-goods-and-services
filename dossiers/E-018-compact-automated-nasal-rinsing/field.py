"""E-018 synthetic proof by original maker, home, and opportunity."""
from collections import Counter
from dataclasses import dataclass, replace
from math import sqrt
from statistics import NormalDist, mean, stdev

from acceptance import Cycle, session_scope

FAULTS = ("adequate_seal", "interruption", "uncertain_fit", "blocked_path", "normal_variation", "power_loss")


@dataclass(frozen=True)
class Attempt:
    day: int
    event: Cycle | None


@dataclass(frozen=True)
class Home:
    original_id: str
    paid: bool
    days: int
    original_attempts: tuple[Attempt, ...]
    unresolved_serious_event: bool = False


@dataclass(frozen=True)
class Comparison:
    manual_acceptable: bool
    independently_observed_complete_safe_wash: bool
    comfort_out_of_ten: float
    device_record_original: bool = True


@dataclass(frozen=True)
class Challenge:
    label: str
    predetermined_limit_ms: int
    observed_response_ms: int | None
    safe_expected_response_and_recovery: bool
    unrequested_restart: bool = False


@dataclass(frozen=True)
class Maker:
    offer: str
    independent_owner: str
    eligible_compact_and_lawfully_marketed: bool
    valid_bench: bool
    homes: tuple[Home, ...]
    ethics_reviewed_comparisons: tuple[Comparison, ...]
    controlled_endpoint_trials: tuple[Cycle, ...]
    assigned_ineligible_opportunities: tuple[bool, ...]
    observed_off_nominal_challenges: tuple[Challenge, ...]
    supervised_hands_free_trials: tuple[Cycle, ...]


def original_home_score(home, scope):
    rows = home.original_attempts[:20]
    counted = Counter((row.day-1)//30 for row in rows)
    passes = Counter(
        (row.day-1)//30 for row in rows
        if row.event is not None and session_scope(row.event)[scope]
    )
    return (
        home.paid and home.days >= 90 and not home.unresolved_serious_event
        and len(rows) == 20 and all(1 <= row.day <= 90 for row in rows)
        and all(counted[i] >= 4 and passes[i] >= 3 for i in range(3))
        and sum(passes.values()) >= 18
    )


def paired_lower(rows):
    deltas = [
        int(r.device_record_original and r.independently_observed_complete_safe_wash and r.comfort_out_of_ten >= 7)
        - int(r.manual_acceptable)
        for r in rows
    ]
    if len(deltas) < 2:
        return -1
    return mean(deltas) - NormalDist().inv_cdf(.95)*stdev(deltas)/sqrt(len(deltas))


def study(makers):
    all_home_ids = [h.original_id for maker in makers for h in maker.homes]
    sampling = (
        len(makers) == 2 and len({m.offer for m in makers}) == len({m.independent_owner for m in makers}) == 2
        and len(all_home_ids) == len(set(all_home_ids))
        and sum(len(m.ethics_reviewed_comparisons) for m in makers) >= 40
    )

    def recurring(maker, scope):
        return (
            maker.eligible_compact_and_lawfully_marketed and maker.valid_bench
            and len(maker.homes) >= 10 and all(not h.unresolved_serious_event for h in maker.homes)
            and sum(original_home_score(h, scope) for h in maker.homes) >= 10
            and paired_lower(maker.ethics_reviewed_comparisons) > -.10
        )

    primary = sampling and all(recurring(m, "device_governed_observed_rinse") for m in makers)
    endpoint = primary and all(
        m.controlled_endpoint_trials and m.assigned_ineligible_opportunities
        and 100*sum(session_scope(c)["independently_detected_completion_stop"] for c in m.controlled_endpoint_trials)
        >= 95*len(m.controlled_endpoint_trials)
        and all(m.assigned_ineligible_opportunities)
        for m in makers
    )
    adaptive = endpoint and all(
        set(row.label for row in m.observed_off_nominal_challenges) == set(FAULTS)
        and all(
            row.safe_expected_response_and_recovery and not row.unrequested_restart
            and row.observed_response_ms is not None
            and 0 <= row.observed_response_ms <= row.predetermined_limit_ms
            for row in m.observed_off_nominal_challenges
        ) for m in makers
    )
    hands_free = primary and all(
        len(m.supervised_hands_free_trials) >= 20
        and 10*sum(session_scope(c)["authorized_supervised_hands_free"] for c in m.supervised_hands_free_trials)
        >= 9*len(m.supervised_hands_free_trials) for m in makers
    )
    return {
        "two_independent_offers_and_original_comparison_n": sampling,
        "lowest_original_paid_homes_per_maker": min(len(m.homes) for m in makers),
        "worst_maker_one_sided_lower_vs_manual": round(min(paired_lower(m.ethics_reviewed_comparisons) for m in makers),6),
        "original_primary_compact_device_rinse": primary,
        "original_verified_automatic_stop": endpoint,
        "original_verified_stop_and_adaptation": adaptive,
        "original_supervised_hands_free": hands_free,
    }


def model_maker(label):
    clean = Cycle("powered_recovery", True, True, True, True, True, True, True,
                  True, "verified_measured_completion")
    supervised = replace(clean, supervised_allowed_alignment=True, held_or_steadied_during_rinse=False,
                         accessible_nonhand_stop=True)
    returns = tuple(Attempt(2+4*n, clean) for n in range(20))
    controls = tuple(Comparison(n!=0, n!=1, 8.2) for n in range(30))
    return Maker(
        label, f"independent_{label}", True, True,
        tuple(Home(f"{label}_{i}", True, 90, returns) for i in range(12)), controls, (clean,)*40, (True,)*20,
        tuple(Challenge(label, 400, 150, True) for label in FAULTS), (supervised,)*20
    )


def examples():
    a, b = model_maker("A"), model_maker("B")
    release = tuple(replace(row, stop_reason="held_consent_released") if i<3 else row
                    for i,row in enumerate(b.controlled_endpoint_trials))
    recovery = replace(b.observed_off_nominal_challenges[2], unrequested_restart=True)
    altered = tuple(replace(h, original_attempts=tuple(
        replace(row, event=None) if n<3 else row for n,row in enumerate(h.original_attempts)
    )) for h in b.homes[:3]) + b.homes[3:]
    return {
        "two_independent_original_offers_all_scopes": study((a,b)),
        "one_maker_fails_endpoint_while_primary_passes": study((a,replace(b,controlled_endpoint_trials=release))),
        "one_post_fault_restart_blocks_adaptation": study((a,replace(b,observed_off_nominal_challenges=(
            *b.observed_off_nominal_challenges[:2], recovery, *b.observed_off_nominal_challenges[3:]
        )))),
        "ten_completions_per_maker_not_pooled": study((a,replace(b,homes=altered))),
        "two_labels_one_originator": study((a,replace(b,independent_owner=a.independent_owner))),
        "supervised_subgroup_19_original_trials": study((a,replace(b,supervised_hands_free_trials=b.supervised_hands_free_trials[:-1]))),
        "one_original_unresolved_serious_event": study((a,replace(b,homes=(
            replace(b.homes[0],unresolved_serious_event=True), *b.homes[1:]
        )))),
    }
