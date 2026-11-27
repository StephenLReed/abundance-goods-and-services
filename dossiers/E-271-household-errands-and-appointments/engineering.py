"""Event-weighted opportunity and independently sampled research funding."""

from math import ceil


def reach():
    for eligible, completes, rebound in ((.55,.80,.20),(.70,.85,.15),(.89,.94,.08)):
        direct = eligible*completes*(1-rebound)
        for access in (.30,.50,.70,.93):
            yield dict(baseline_eligible=eligible,completed_among_reached=completes,rebound_share=rebound,
                       reached_event_share=access,net_stop_reduction=round(access*direct,5),
                       reach_required_25=round(.25/direct,5),reach_required_50=round(.50/direct,5))


def burden():
    for name,g,s,voluntary,provider in (("base",2,1,1,3),("central",6,4,2,8),("high",9,6,4,12)):
        yield dict(case=name,goods_stops_avoided=g,service_stops_avoided=s,new_elective_tours=voluntary,
                   resident_minutes_net_from_removed_stops=g*22+s*30,
                   resident_minutes_after_added_social_travel=g*22+s*30-voluntary*35,
                   attributable_provider_trips=provider)


def survey_precision():
    for goal in (.015,.025,.04):
        for deff in (1.5,2.4,4):
            # Planning illustration for unit-relative person-level score, not survey proof.
            yield dict(target_se=goal,design_effect=deff,illustrative_sd=.58,
                       original_people_if_complete=ceil(deff*(.58/goal)**2),
                       invited_people_at_64pct_response=ceil(deff*(.58/goal)**2/.64))


def panel_cost():
    structure=(2.2,2.6,3.2,3.8,4.7,5.3,6.4,9.0,11.8,7.3)
    for case,share,mult,bridge,later in (("central",.62,1,True,0),("high",.76,1,True,1),
                                         ("baseline_bridge_failure",.62,1,False,0),("high_panel_overrun",.76,1.30,True,1)):
        present=0
        for year,planned in enumerate(structure,2028):
            factor=1
            if year>=2035:
                factor=1 if bridge else .57
                if bridge and not later:
                    factor=.89
            spend=planned*mult*factor
            present+=spend*(1-share)/1.12**(year-2027)
            yield dict(case=case,calendar_year=year,dated_baseline_bridge_available=bridge,gross_spend=round(spend*1e6),
                       assumed_partner_funding=round(spend*share*1e6),present_unfunded_gap=round(present*1e6))
