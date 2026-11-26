"""E-109 seasonal observation planning and independent forecast checks."""
from dataclasses import dataclass, replace
from math import comb, exp, lgamma, log


def batch_probability(n, mean, dependence):
    """Within-window exchangeable screening approximation; zero dependence is binomial."""
    if dependence == 0:
        return [comb(n,k)*mean**k*(1-mean)**(n-k) for k in range(n+1)]
    strength = 1/dependence - 1
    a,b = mean*strength,(1-mean)*strength

    def log_beta(x,y):
        return lgamma(x)+lgamma(y)-lgamma(x+y)

    return [
        exp(log(comb(n,k))+log_beta(k+a,n-k+b)-log_beta(a,b)) for k in range(n+1)
    ]


def seasonal_campaign():
    for case, scheduled, clear, readiness, geometry_given_clear, correlation in (
        ("low_usable_weather", 18, .53, .91, .44, .14),
        ("balanced_assigned_nights", 24, .68, .96, .66, .08),
        ("snow_and_horizon_interruptions", 29, .48, .92, .55, .14),
        ("extra_good_nights_and_redundancy", 32, .71, .98, .66, .04)
    ):
        effective = clear*readiness*geometry_given_clear
        independent = batch_probability(scheduled,effective,0)
        grouped = batch_probability(scheduled,effective,correlation)

        def joint(a,b):
            return sum(p*q for i,p in enumerate(a) for j,q in enumerate(b) if i>=1 and j>=1 and i+j>=10)

        yield {
            "case":case, "original_scheduled_nights_per_window":scheduled, "clear_share":clear,
            "instrument_and_controls_ready_given_scheduled":readiness,
            "physical_match_and_unaided_visibility_given_clear_and_ready":geometry_given_clear,
            "illustrative_within_window_correlation":correlation, "expected_success_nights_two_windows":round(2*scheduled*effective,3),
            "success_10_unique_with_both_windows_independent":round(joint(independent,independent),6),
            "success_with_exchangeable_within_window_correlation":round(joint(grouped,grouped),6)
        }


@dataclass(frozen=True)
class AssignedWindow:
    record_id: str
    observed_qualifies: bool | None
    candidate_prob: float | None
    ordinary_model_prob: float
    original_timing_tolerance: bool
    all_claims_timestamped_before_observation: bool


def service_gate(windows):
    source = {row.record_id:row for row in windows}
    usable = [
        w for w in windows if w.observed_qualifies is not None and w.candidate_prob is not None
        and w.all_claims_timestamped_before_observation and 0 <= w.candidate_prob <= 1
        and 0 <= w.ordinary_model_prob <= 1
    ]
    actual_events = sum(w.observed_qualifies for w in usable)
    positive = [w for w in usable if w.candidate_prob>=.65]
    timely_correct = sum(w.observed_qualifies and w.original_timing_tolerance for w in positive)
    accuracy = timely_correct/len(positive) if positive else 0
    recall = timely_correct/actual_events if actual_events else 0
    if usable:
        brier = sum((float(w.observed_qualifies)-w.candidate_prob)**2 for w in usable)/len(usable)
        base = sum((float(w.observed_qualifies)-w.ordinary_model_prob)**2 for w in usable)/len(usable)
    else:
        brier = base = None
    fraction = len(usable)/len(windows) if windows else 0
    return {
        "original_assigned":len(windows), "verified_and_timestamped":len(usable),
        "adequately_observed_fraction":round(fraction,6), "alerts_issued_at_0_65_threshold":len(positive),
        "timely_alert_precision":round(accuracy,6), "timely_alert_recall":round(recall,6),
        "candidate_brier":round(brier,6) if brier is not None else None,
        "ordinary_model_brier":round(base,6) if base is not None else None,
        "illustrative_public_forecast_gate":(
            len(source)==len(windows) and len(windows)>=50 and fraction>=.9 and len(positive)>=10
            and accuracy>=.8 and recall>=.6 and brier is not None and brier<base
        )
    }


def forecast_examples():
    reference = tuple(
        AssignedWindow(str(i),i<36,.90 if i<32 else (.42 if i<36 else (.70 if i<40 else .14)),
                       .45 if i<56 else .23,i not in (1,2),True) for i in range(100)
    )
    original_missed = tuple(
        replace(row,observed_qualifies=None) if i<18 else row for i,row in enumerate(reference)
    )
    edited_after = tuple(
        replace(row,all_claims_timestamped_before_observation=False) if i<15 else row for i,row in enumerate(reference)
    )
    too_many = tuple(replace(row,candidate_prob=.85) for row in reference)
    return {
        "reference_held_out":service_gate(reference),
        "wrong_early_predictions_are_retained":service_gate(too_many),
        "critical_original_labels_absent":service_gate(original_missed),
        "post_event_edits_cannot_recover_coverage":service_gate(edited_after)
    }
