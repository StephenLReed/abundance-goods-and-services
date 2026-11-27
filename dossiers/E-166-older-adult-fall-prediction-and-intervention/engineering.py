"""Timing and coverage relationships for independent evidence planning."""

from itertools import product
from math import sqrt


def timing():
    for drop, travel, accel in product((.35,.50,.75),(.08,.20,.35),(.75,1,2)):
        fall=sqrt(2*drop/9.81)
        transit=2*sqrt(travel/accel)
        yield dict(ideal_illustrative_drop_m=drop,assumed_support_travel_m=travel,
                   ideal_symmetric_acceleration_m_per_s2=accel,illustrative_free_drop_ms=round(1000*fall,2),
                   ideal_rest_to_rest_transit_ms=round(1000*transit,2),
                   ideal_ms_left_for_everything_else=round(1000*(fall-transit),2))


def signal():
    for onset_rate, sensitivity, false_per100 in product((.002,.02,.2,.6),(.8,.9),(.2,.5,1)):
        caught=onset_rate*sensitivity
        yield dict(independently_eligible_events_per_100_hours=onset_rate,sensitivity=sensitivity,
                   unnecessary_per_100_hours=false_per100,true_per_100_hours=round(caught,5),
                   positive_predictive_fraction=round(caught/(caught+false_per100),6))


def field_yield():
    for monitored,in_zone,detection,reachable,arrest in product((.45,.75,.95),(.18,.38,.72),(.94,.98),(.57,.88,.97),(.9,.91,.98)):
        protected=detection*reachable*arrest
        yield dict(all_wake_time_monitored=monitored,monitored_time_eligible_zone=in_zone,detected=detection,
                   reachable_given_detected=reachable,successful_of_reachable=arrest,
                   conditional_in_zone_recovery=round(protected,6),zero_external_arrest_uniform_rate_example=round(monitored*in_zone*protected,6))


def confidence():
    for good,total in ((9,10),(18,20),(90,100),(207,220),(294,300)):
        p=good/total
        z=1.96
        denom=1+z*z/total
        center=(p+z*z/(2*total))/denom
        margin=z*sqrt(p*(1-p)/total+z*z/(4*total*total))/denom
        yield dict(assumed_independent_events=total,success=good,wilson95_low=round(center-margin,6),wilson95_high=round(center+margin,6))


def zone_cost():
    for equipment, upkeep, capital_rate, commissioned, minutes, assisted_rate in product(
            (8500,14500,22000),(450,980,2200),(.16,.20),(.45,.74,.90),(15,38),(38,68)):
        annual=capital_rate*equipment+upkeep+minutes*12*assisted_rate/60
        yield dict(installed_capital=equipment,annual_upkeep=upkeep,capital_charge=capital_rate,
                   readiness_fraction_of_intended_capacity=commissioned,monthly_staff_minutes=minutes,
                   skilled_hourly_cash=assisted_rate,annual_direct=round(annual,2),
                   annual_direct_per_available_home_equivalent=round(annual/commissioned,2))
