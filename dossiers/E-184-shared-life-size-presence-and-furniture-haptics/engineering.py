"""Replay context geometry, independent local delays and installed cost."""

from itertools import product
from math import atan, degrees, sqrt


def geometry():
    for panel,seat_gap,distance,payload,duration in product((55,65,85),(0.8,1,1.4),(1.5,2,3),(20,30,100),(10,15,30)):
        width=panel*.0254*16/sqrt(337)
        height=panel*.0254*9/sqrt(337)
        yield dict(panel_diagonal_inches=panel,width_m=round(width,6),height_m=round(height,6),
                   local_viewer_lateral_gap_m=seat_gap,perpendicular_distance_m=distance,
                   two_seat_angle_deg=round(2*degrees(atan(seat_gap/(2*distance))),6),
                   payload_mbit_s=payload,duration_minutes=duration,one_direction_gb=payload*duration*60/8000)


def timing():
    for video,cue,jitter,align in product((115,133,190,230),(85,110,155,221),(0,30,60,100),(False,True)):
        v=video+jitter
        a=max(v,cue) if align else cue
        yield dict(assumed_video_base_ms=video,assumed_cue_base_ms=cue,extra_video_delay_ms=jitter,
                   align_cue_to_presentation=align,video_presentation_ms=v,cue_presentation_ms=a,
                   cue_minus_video_ms=a-v,p95_surrogate_within_both_limits=max(v,a)<=250 and abs(a-v)<=80)


def room_cost():
    for capital,keep,calls,partner in product((1650,4100,14900),(145,350,860),(18,48,104),(0,3.4,8.2)):
        annual=.17*capital+keep+calls*partner
        yield dict(installed_equipment=capital, annual_carry_rate=.17,annual_support_and_maintenance=keep,
                   accepted_calls_per_year=calls,assessed_data_and_support_per_call=partner,
                   direct_system_cost_per_year=round(annual,4),direct_cost_per_call=round(annual/calls,4))
