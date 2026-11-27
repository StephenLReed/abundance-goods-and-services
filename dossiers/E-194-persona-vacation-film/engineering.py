"""Illustrative private transfer and deadline budget."""

from itertools import product


def transferable_bytes(minutes,megabits_per_second):
    return minutes*60*megabits_per_second*1_000_000/8


def transfer_hours(bytes_pending,goodput_mbps):
    return bytes_pending*8/(goodput_mbps*1_000_000*3600)


def delay_grid():
    for duration,source_rate,proxy_rate,network,preloaded,review in product(
        (15,45,90,180),(12,35,60),(1.5,3.5),(3,8,15,28,80),(.0,.50,.90),(.1,.5,2,8)
    ):
        raw=transferable_bytes(duration,source_rate)
        proxy=transferable_bytes(duration,proxy_rate)
        first=transfer_hours(proxy*(1-preloaded),network)
        full=transfer_hours(raw*(1-preloaded),network)
        source_slices_fraction=.14
        proxy_then_selected=first+transfer_hours(raw*source_slices_fraction*(1-preloaded),network)
        delivery_fixed_hours=.45
        yield dict(original_authorized_video_min=duration,raw_mbps=source_rate,proxy_mbps=proxy_rate,
                   verified_upload_goodput_mbps=network,fraction_preingested=preloaded,owner_async_review_hours=review,
                   raw_gb=round(raw/1e9,4),proxy_gb=round(proxy/1e9,4),raw_transfer_hours=round(full,4),
                   selected_render_workflow_transfer_hours=round(proxy_then_selected,4),
                   full_path_elapsed_h=round(full+review+delivery_fixed_hours,4),
                   proxy_path_elapsed_h=round(proxy_then_selected+review+delivery_fixed_hours,4),
                   full_path_within_24h=full+review+delivery_fixed_hours<=24,
                   proxy_path_within_24h=proxy_then_selected+review+delivery_fixed_hours<=24,
                   consent_complete_assumed=True)


def withdrawal_no_event_upper(tested_challenges,confidence=.95):
    if tested_challenges<=0 or not 0<confidence<1:
        raise ValueError("Require positive challenge count and confidence strictly between zero and one.")
    return 1-(1-confidence)**(1/tested_challenges)
