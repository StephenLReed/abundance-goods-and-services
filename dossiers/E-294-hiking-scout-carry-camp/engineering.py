"""Replay independent stage assumptions and same-trip conditional scouting requirements."""

from itertools import product


def joined_reliability():
    for parent, scout_given_parent, common in product((.82,.89,.92,.945,.97),(.86,.92,.956,.98,.995),(0,.018,.05)):
        joined = parent*scout_given_parent*(1-common)
        need = .90/(parent*(1-common))
        yield dict(qualified_same_trip_carry_camp_share=parent,scout_pass_share_given_parent=scout_given_parent,
                   additional_shared_scouting_disruption=common,hypothetical_joint=round(joined,7),
                   minimum_conditional_scout_to_clear_joint=round(need,7),joint_floor_feasible=need<=1,
                   modeled_joint_threshold=joined>=.90)


def route_clock():
    for assumed_route_ahead, speed_kph, independently_measured_delivery_min in product(
        (300,450,650,1000),(2.2,3.5,4.7),(1,2.5,4,6)
    ):
        proxy_walking_min=60*assumed_route_ahead/(1000*speed_kph)
        # This assumes the last practical route decision is at the full projected distance.
        remaining=proxy_walking_min-independently_measured_delivery_min
        yield dict(covered_metres_ahead=assumed_route_ahead,assumed_walking_speed_kph=speed_kph,
                   model_report_delay_min=independently_measured_delivery_min,decision_lead_proxy_min=round(remaining,5),
                   illustrative_holds_five_minutes=remaining>=5)
