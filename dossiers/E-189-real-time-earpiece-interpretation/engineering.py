"""Interpretation delay, fidelity and hardware duty sensitivities."""

from itertools import product
from math import prod


def timing():
    for endpoint,lookahead,asr,model,playout,wire in product(
            ("local","brokered"),(.35,.65,1.1,1.55),(.23,.44,.76),(.3,.66,1.2),(.22,.42),(.05,.35,.95)):
        travel=wire if endpoint=="brokered" else 0
        total=lookahead+asr+model+playout+travel
        yield dict(endpoint=endpoint,committed_lookahead_s=lookahead,capture_and_recognition_s=asr,interpretation_s=model,
                   playout_s=playout,network_and_broker_queue_s=travel,nominal_serial_anchor_to_target_s=round(total,6),
                   within_quiet_threshold=total<=3,within_robust_threshold=total<=4)


def reliability():
    for classes,conditional,noise,abstain in product((2,4,8,12),(.94,.96,.98,.995),(.92,.98,1),(0,.03,.08)):
        allfacts=conditional**classes*noise*(1-abstain)
        yield dict(original_opportunities=classes,illustrative_independent_per_anchor_fidelity=conditional,
                   common_acoustic_retention=noise,abstained_fraction=abstain,
                   modeled_all_facts_original_delivery=round(allfacts,6),
                   illustrative_end_to_end_marginal_fidelity=round(prod((conditional,noise,1-abstain)),6))


def duty():
    for watt_hours,compute,radio,usage in product((12,17,22),(.65,1.2,2.3,3.7),(.18,.36,.65),(.2,.45,.80)):
        daily=compute*usage+radio
        yield dict(phone_usable_pack_wh=watt_hours,incremental_while_active_compute_w=compute,
                   interval_radio_and_ready_w=radio,active_duty_fraction=usage,runtime_hours_increment_only=round(watt_hours/daily,4))
