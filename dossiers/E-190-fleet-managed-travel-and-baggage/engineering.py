"""Calculate original itinerary time budgets and qualification sensitivities."""

from itertools import product
from math import prod


def travel_budgets():
    for lead,transit,delay,room,min_before,return_motion,wash in product(
        (48,72,96),(28,42,62),(0,12,24,36),(4,8,12),(1,),(8,24,48),(3,8,24,48)
    ):
        elapsed=transit+delay+room
        ready_margin=lead-elapsed
        yield dict(dispatch_hours_before_scheduled_arrival=lead,transport_hours=transit,
                   missed_dispatch_hours=delay,room_authorization_and_setup_hours=room,
                   minimum_arrival_buffer_hours=min_before,gross_hours_remaining_before_scheduled_arrival=ready_margin,
                   margin_after_required_buffer=ready_margin-min_before,
                   staged_room_ready_before_original_scheduled_arrival=ready_margin>=min_before,
                   home_return_motion_hours_after_scheduled_return=return_motion,
                   elapsed_laundry_and_home_putaway_hours=wash,
                   return_total_hours_from_original_schedule=return_motion+wash,
                   quoted_later_gate_screen=wash<=48 and return_motion+wash<=72)


def joint_qualification():
    for base,poor,handoff,weather_hold,item in product(
        (.965,.98,.99,.995),(.88,.92,.96),(0,.04,.12),(.001,.025,.1),(.98,.995,.9985)
    ):
        milestones=(base,base,base*(1-handoff),base,base,base)
        conditional=prod(milestones)
        shared=(1-weather_hold)*conditional+weather_hold*conditional*poor**3
        yield dict(normal_equal_component_first_pass=base,room_access_or_handoff_interruption=handoff,
                   stress_state_probability=weather_hold,stress_retention_per_affected_stage=poor,
                   ordinary_conditional_six_stage_pass=round(conditional,6),stress_mixture_six_stage_pass=round(shared,6),
                   independent_original_item_first_accuracy=item,all_twelve_items_accurate=round(item**12,6),
                   six_stage_gate_qualified=shared>=.90)
