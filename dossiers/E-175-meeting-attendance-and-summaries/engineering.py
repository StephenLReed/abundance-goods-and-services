"""Replay conditional brief reliability and organization-wide time budgets."""

from itertools import product
from math import prod


def chain():
    for admission,capture,extraction,deadline,material_facts in product(
            (.94,.97,.99,.997),(.93,.97,.99,.997),(.93,.97,.98,.992),(.96,.98,.995),(5,8,12)):
        yield dict(independent_admission=admission,usable_capture_conditional=capture,factual_extraction_conditional=extraction,
                   correct_recipient_by_deadline_conditional=deadline,required_material_facts=material_facts,
                   nominal_whole_first_brief_rate=round(prod((admission,capture,extraction,deadline)),6),
                   illustrative_all_facts_correct_independent=round(extraction**material_facts,6))


def time_budget():
    for staff,sessions,attached,note,followup,rework in product((100,1000),(2,5,10),(25,40,60),(10,18,35),
                                                                 (0,6,13),(0,4,12)):
        baseline=staff*sessions*attached
        agent=staff*sessions*(note+followup+rework)
        yield dict(recipients=staff,replaced_sessions_per_recipient=sessions,baseline_meeting_minutes=attached,
                   direct_recipient_review_minutes=note,other_staff_coordination_minutes_allocated_per_event=followup,
                   rework_minutes_per_event=rework,gross_recipient_difference_hours=round(staff*sessions*(attached-note)/60,4),
                   indicated_net_human_coord_difference_hours=round((baseline-agent)/60,4),
                   reduction_fraction=round((baseline-agent)/baseline,6),passes_percent_floor_in_illustration=5*agent<=4*baseline)
