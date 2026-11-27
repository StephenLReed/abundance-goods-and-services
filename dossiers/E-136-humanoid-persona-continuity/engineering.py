"""Compute archive sizes, transfer windows and original audit chances."""

from itertools import product
from math import comb, prod


def storage():
    for years,events,tokens,media_hours,video_mbps,mbps in product((2,5,10,22),(10,20,60),(700,2000,5000),
                                                                 (0,.5,2),(.0,1,3),(5,20,80)):
        days=365*years
        text=days*events*tokens*4
        embeddings=days*events*768*2
        audio=days*media_hours*3600*16000*2
        video=days*media_hours*3600*video_mbps*1e6/8
        def hours(n):
            return n*8/(mbps*1e6*3600)
        yield dict(history_years=years,events_per_day=events,tokens_per_event=tokens,hypothetical_raw_media_hours_per_day=media_hours,
                   sustained_payload_mbps=mbps,text_gb=round(text/1e9,6),embeddings_gb=round(embeddings/1e9,6),
                   audio_gb=round(audio/1e9,6),video_gb=round(video/1e9,6),video_mbps=video_mbps,
                   curated_transfer_hours=round(hours(text+embeddings),6),
                   simulated_raw_transfer_hours=round(hours(audio+video+text+embeddings),6))


def assurance():
    for record,retrieved,context,render,release,repair in product((.96,.99,.998),(.90,.95,.98),(.90,.94,.985),
                                                              (.94,.97,.995),(.89,.96,.99),(.90,.96,.99)):
        point=prod((record,retrieved,context,render))
        meets_items=sum(comb(50,k)*point**k*(1-point)**(50-k) for k in range(43,51))
        site=meets_items*release*repair
        supplier=sum(comb(8,k)*site**k*(1-site)**(8-k) for k in range(5,9))
        yield dict(authorized_record=record,retrieved=retrieved,current_context=context,faithful_answer=render,
                   grant_scope_and_serial_identity=release,repair_and_resume_clock=repair,correct_memory_toy=round(point,6),
                   at_least_43_of_50_iid=round(meets_items,6),illustrative_two_suppliers_at_5_of_8=round(supplier**2,6))
