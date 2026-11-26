"""Independent propagation and decision screens for the E-119 design."""

from collections import defaultdict
from csv import DictReader
from itertools import product
from math import ceil, comb, log10
from pathlib import Path
from statistics import NormalDist, median

SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/quiet-electric-vehicle-sound")
TRANSCRIPT = SOURCE / "QE00-us-test-runs.csv"
IDEAL_LOSS = 20 * log10(7.5/2)


def energy(level):
    return 10**(level/10)


def sum_db(*levels):
    return 10*log10(sum(map(energy, levels)))


def max_remaining(screen, *levels):
    remaining = energy(screen)-sum(map(energy,levels))
    return 10*log10(remaining) if remaining > 0 else None


def report_reference():
    readings = defaultdict(dict)
    with TRANSCRIPT.open(newline="") as stream:
        for row in DictReader(stream):
            readings[row["model"], row["condition"]][row["side"]] = [float(row[f"run{i}"]) for i in range(1,5)]
    for (model, condition), sides in readings.items():
        m = max(median(n) for n in sides.values())
        all_runs = [v for measured in sides.values() for v in measured]
        moving_targets = condition in ("11 km/h","21 km/h")
        yield {
            "nhtsa_model":model, "nhtsa_condition":condition,"distinct_positions":len(sides),"actual_nhtsa_mic_distance_m":2,
            "minimum_observed_dba":min(all_runs),"maximum_observed_dba":max(all_runs),"loudest_mic_median":round(m,2),
            "projected_not_observed_7_5m_median_plus_40dba_background":round(sum_db(m-IDEAL_LOSS,40),2) if moving_targets else "",
            "projected_not_observed_7_5m_maximum_plus_40dba_background":round(sum_db(max(all_runs)-IDEAL_LOSS,40),2) if moving_targets else "",
        }


def design_budget():
    # These levels already refer to individual contributions at the observer, not the separate vehicle certification fixture.
    for design, tire, drivetrain, alert, background in (
        ("quiet_compact",49,42,45,37),("qualified_reference",51,44,47,40),
        ("coarse_pavement_or_winter_tire",54,46,47,40),("late_model_wide_tire",56,43,47,40),
    ):
        for speed,motion_adjustment in ((10,-4),(20,0)):
            wheels = tire+motion_adjustment
            drive = drivetrain + motion_adjustment*.25
            warning = alert if speed==20 else alert-2
            gross = sum_db(wheels,drive,warning,background)
            target = max_remaining(55,wheels,drive,background)
            guard = max_remaining(53,wheels,drive,background)
            yield {
                "case":design,"comparison_speed_kph":speed,"first_rolling_contribution_at_7_5m_dba":wheels,
                "powertrain_and_accessory_contribution_at_7_5m_dba":drive,"warning_contribution_at_7_5m_dba":warning,
                "background_at_7_5m_dba":background,"computed_a_weighted_sum":round(gross,2),
                "headroom_to_55_combined_dba":round(55-gross,2),
                "max_remaining_at_55_for_warning_dba":round(target,2) if target is not None else "",
                "max_remaining_at_53_for_warning_dba":round(guard,2) if guard is not None else "",
                "mandatory_dedicated_federal_compliance_independent":True,
            }


def propagation_sensitivity():
    for first_db, distance_loss, background in product((60,63,66.15,67.75),(8.5,IDEAL_LOSS,14), (33,37,40)):
        level = sum_db(first_db-distance_loss,background)
        yield {
            "near_field_reference_dba":first_db,"assumed_loss_between_the_two_positions_dba":round(distance_loss,3),
            "background_dba":background,"far_screen_dba":round(level,2),"passes_arithmetic_55_screen":level<=55,
        }


def sampling_sensitivity():
    # Integrate a hypothetical common production/lot deviation and independent per-run repeat error.
    common = NormalDist(0, .85)
    variation = NormalDist(0, .65)
    scenarios = [-3 + .025*i for i in range(241)]
    weights = [common.cdf(x+.0125)-common.cdf(x-.0125) for x in scenarios]
    norm = sum(weights)
    for predicted20 in (52,53,54,55):
        base = (predicted20-3.5,predicted20-3,predicted20-.3,predicted20)
        for n in (3,5,7):
            middle = (n+1)//2
            for limit in (53,55):
                weighted_median = weighted_all = 0
                for shift,weight in zip(scenarios,weights,strict=True):
                    p_set = [variation.cdf(limit-c-shift) for c in base]
                    group = [sum(comb(n,k)*p**k*(1-p)**(n-k) for k in range(middle,n+1)) for p in p_set]
                    combined = group[0]*group[1]*group[2]*group[3]
                    all_good = (p_set[0]*p_set[1]*p_set[2]*p_set[3])**n
                    weighted_median += weight*combined/norm
                    weighted_all += weight*all_good/norm
                yield {
                    "assumed_mean_loudest_side_at_20_kph_dba":predicted20,"independent_run_error_sd_dba":.65,
                    "common_production_and_test_lot_shift_sd_dba":.85,"complete_runs_per_side_per_speed":n,
                    "screen_threshold":limit,"sensitivity_chance_all_four_medians_at_or_below":round(weighted_median,6),
                    "sensitivity_chance_all_individual_observations_at_or_below":round(weighted_all,6),
                }


def listener_context():
    for label, distance in (("Volpe_selected_conventional_playback",41*.3048),
                            ("Volpe_selected_shaped_signal_playback",72*.3048)):
        for speed in (10,20):
            yield {
                "test_context":label,"selected_mean_detection_m":round(distance,2),"illustrative_vehicle_speed_kph":speed,
                "simple_distance_over_speed_seconds":round(distance/(speed/3.6),2),
                "no_intersection_safety_inference_from_playback":True,
            }


def conformity_plant(deliveries):
    for label, volume in deliveries:
        for sampling_interval, test_duration in ((1000,2.1),(500,2.3),(250,2.5)):
            productive_h = 250*2*7*.8
            secondary = ceil(volume/sampling_interval)
            automation = ceil(volume*2/60/productive_h)
            track_hours = secondary*test_duration
            track_bays = ceil(track_hours/productive_h)
            yield {
                "case":label,"released_and_mapped_annual_vehicle_volume":volume,"sample_interval_per_production_vehicles":sampling_interval,
                "whole_vehicle_track_sample_cars":secondary,"productive_hours_per_station_year":productive_h,
                "acoustic_track_hours":round(track_hours),"distinct_track_equivalents":track_bays,
                "endline_check_equivalents_2min_every_vehicle":automation,
                "illustrative_endline_and_track_capital":automation*230000+track_bays*1350000,
            }
