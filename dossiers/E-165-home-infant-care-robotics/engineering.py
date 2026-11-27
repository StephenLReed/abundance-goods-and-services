"""Screen audit denominators and routine alert workload for supervised services."""

from itertools import product
from math import ceil, log


def monitoring_evidence():
    for hours,rate,coverage,sensitivity,response,false_per100 in product(
            (100,200,500,1000),(.05,.15,.50),(.95,.98,.995),(.85,.90,.96),(.85,.90,.97),(.5,2,5)):
        genuine=rate*hours
        uncovered=(1-coverage)*hours
        detected=genuine*coverage*sensitivity
        acted=detected*response
        false_alerts=(hours-genuine)*false_per100/100
        total=detected+false_alerts
        yield dict(original_hours=hours,observation_coverage=coverage,missing_clock_hours=round(uncovered,5),
                   toy_actionable_opportunities=round(genuine,5),detection_given_coverage=sensitivity,
                   action_given_detection=response,genuine_actions_completed_expected=round(acted,5),
                   false_alerts_per_100_no_event_hours=false_per100,expected_all_alerts=round(total,5),
                   expected_genuine_share_of_all_alerts=round(detected/total,5),
                   effective_original_actionable_detection_expected=round(detected/genuine,6),
                   case_planning_actionable_count_floor=genuine>=50)


def zero_events_required(risk,confidence=.95):
    if not 0<risk<1 or not 0<confidence<1:
        raise ValueError("Use interior probabilities for the independent sample sensitivity.")
    return ceil(log(1-confidence)/log(1-risk))
