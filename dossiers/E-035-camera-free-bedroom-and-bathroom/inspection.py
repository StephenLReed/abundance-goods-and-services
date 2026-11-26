"""Installed-path disclosure and an independent synthetic feature-combination check."""

from collections import Counter, defaultdict
from itertools import product
from random import Random

STRICT={"touch","pressure","temperature","chemistry","equipment_state"}
EXPECTED=("bed_sensor","bed_appliance","bed_maintenance","bath_sensor","bath_appliance","bath_maintenance","adjacent_bed","adjacent_bath")


def inventory(scenario, home):
    for path,signal in zip(EXPECTED,("pressure","equipment_state","equipment_state","chemistry","touch","temperature","equipment_state","equipment_state")):
        room="bath" if "bath" in path else "bed"
        verified=True
        camera=capture=isolation=locked_restore=False
        if scenario=="coarse_radio" and path=="bed_sensor":
            signal="coarse_radio"
        if scenario=="microphone_present" and path=="bath_sensor":
            signal="audio_coarse"
        if scenario in {"isolated_camera","software_only_disable","isolated_not_restored","active_optics"} and path=="adjacent_bath":
            camera=True
            capture=scenario=="active_optics"
            isolation=scenario in {"isolated_camera","isolated_not_restored"}
            locked_restore=scenario=="isolated_camera"
        if scenario=="depth_volume_capture" and path=="bed_maintenance":
            signal="depth_volume"
            camera=capture=True
        if scenario=="thermal_frame_capture" and path=="bath_maintenance":
            signal="thermal_frame"
            camera=capture=True
        if scenario=="service_port_uninspected" and path=="bath_maintenance" and home%3==0:
            verified=False
        if scenario=="hidden_second_region_connector" and path=="bed_maintenance" and home>=10:
            verified=False
        yield {"scenario":scenario,"home":f"H{home+1:02}","path":path,"room":room,"feature_kind":signal,
               "inspected":verified,"imaging_hardware_present":camera,"observed_image_capture":capture,
               "durable_hardware_isolation":isolation,"isolation_persists_service_and_restore":locked_restore}


def fusion_examples():
    """Blinded synthetic labels for forbidden four-way posture/geometry discrimination.

    A fingerprint can be passed as one small feature yet two streams jointly
    identify the forbidden label. Each individual measurement is weak.
    """
    rng=Random(177)
    for setup in ("independent_coarse","feature_combination_leak"):
        training,testing=[],[]
        for group,target in (("calibration",training),("held_out",testing)):
            for label,i in product(range(4),range(96)):
                shared=rng.randrange(4)
                feature1=shared
                feature2=(label+shared)%4 if setup=="feature_combination_leak" else rng.randrange(4)
                target.append((feature1,feature2,label))
        forbidden=False
        rows=[]
        for indexes in ((0,),(1,),(0,1)):
            counts=defaultdict(Counter)
            for trial in training:
                counts[tuple(trial[i] for i in indexes)][trial[2]]+=1
            correct=0
            for trial in testing:
                key=tuple(trial[i] for i in indexes)
                predicted=counts[key].most_common(1)[0][0] if counts[key] else -1
                correct+=predicted==trial[2]
            accuracy=correct/len(testing)
            # Engineering review starts well above four-class chance of .25.
            triggered=accuracy>=.40
            forbidden|=triggered
            rows.append({"profile":setup,"examined_streams":"both" if len(indexes)==2 else f"stream_{indexes[0]+1}",
                         "training_synthetic_states":len(training),"held_out_synthetic_states":len(testing),
                         "held_accuracy":round(accuracy,7),"four_class_baseline":.25,
                         "privacy_review_trigger_at_40_percent":triggered})
        yield setup,forbidden,rows


def scope(rows, fusion_risk):
    expected={r["path"] for r in rows}==set(EXPECTED)
    primary=expected and not fusion_risk and all(
        r["inspected"] and not r["observed_image_capture"]
        and (not r["imaging_hardware_present"] or r["durable_hardware_isolation"] and r["isolation_persists_service_and_restore"])
        for r in rows
    )
    literal=primary and not any(r["imaging_hardware_present"] for r in rows)
    strict=primary and all(r["feature_kind"] in STRICT for r in rows)
    return primary,strict,literal
