"""Synthetic occupied cooling, delivered-air and thermal-storage evidence."""

from random import Random
from statistics import mean, stdev


CLIMATES=((28.,45.),(30.,60.))
CASES=(
    "integrated_fan_with_net_occupant_effect","independent_thermoelectric_below_ambient",
    "verified_vapor_compression","forced_air_and_latent_storage_together","nominal_cold_coil_low_delivered_flow",
    "warm_body_spillover_erases_net_heat_removal","cold_coil_without_occupied_effect","only_first_twenty_minutes_are_cold",
    "warm_humid_condition_incomplete","missing_condensate_accounting","latent_mode_exhausts_before_hour",
    "latent_material_reset_is_not_witnessed","latent_storage_without_contact_layer_air","separate_task_air_module","separate_task_fan",
)


def originals(case):
    rng=Random(45206)
    true_heat_pumping=case in {
        "independent_thermoelectric_below_ambient","verified_vapor_compression",
        "nominal_cold_coil_low_delivered_flow","cold_coil_without_occupied_effect","only_first_twenty_minutes_are_cold",
        "warm_humid_condition_incomplete","missing_condensate_accounting","separate_task_air_module",
    }
    integrated=case not in {"separate_task_air_module","separate_task_fan"}
    latent=case in {"forced_air_and_latent_storage_together","latent_mode_exhausts_before_hour",
                    "latent_material_reset_is_not_witnessed","latent_storage_without_contact_layer_air"}
    compressor=case=="verified_vapor_compression"
    for ambient,humidity in CLIMATES:
        for replicate in range(8):
            load_variation=rng.uniform(-1,1)
            for minute in range(60):
                seat_flow=2.1
                back_flow=2.0
                delta=2.65 if true_heat_pumping else .12
                extra_latent=4.8 if latent else 0.
                heat_seat=8.7+load_variation+rng.uniform(-.3,.3)
                heat_back=5.6+rng.uniform(-.2,.2)
                remaining_body=-.80
                ready=not(case=="warm_humid_condition_incomplete" and ambient==30 and minute>=44)
                condensate_accounted=case!="missing_condensate_accounting" or ambient==28
                if case=="nominal_cold_coil_low_delivered_flow":
                    seat_flow,back_flow=.60,.85
                if case=="cold_coil_without_occupied_effect":
                    heat_seat,heat_back=2.2,1.8
                if case=="warm_body_spillover_erases_net_heat_removal":
                    remaining_body=-8.
                if case=="only_first_twenty_minutes_are_cold" and minute>=20:
                    delta=.20
                if case=="latent_mode_exhausts_before_hour" and minute>=17:
                    extra_latent=0.
                    heat_seat=3.8
                if not ready:
                    seat_flow=back_flow=0.
                    heat_seat=heat_back=remaining_body=0.
                cold_seat=ambient-delta
                cold_back=cold_seat+.12
                total_flow=seat_flow+back_flow
                delivered=(cold_seat*seat_flow+cold_back*back_flow)/total_flow if total_flow else None
                output=heat_seat+heat_back+remaining_body
                electric=(28. if compressor else 49.) if true_heat_pumping else 4.8
                cold_side=30. if true_heat_pumping else 0.
                yield {"case":case,"original_room_c":ambient,"original_room_rh_percent":humidity,
                       "original_replicate":replicate,"minute_in_60_minute_scored_interval":minute,
                       "true_independent_background_c":ambient,"seat_terminal_air_c_under_load":cold_seat,
                       "back_terminal_air_c_under_load":cold_back,"occupant_side_seat_flow_litre_s":seat_flow,
                       "occupant_side_back_flow_litre_s":back_flow,
                       "occupant_side_flow_weighted_air_kelvin_below_room":round(ambient-delivered,5) if delivered is not None else "",
                       "extra_seat_heat_removal_w_vs_identical_inactive":round(heat_seat,5),
                       "extra_back_heat_removal_w_vs_identical_inactive":round(heat_back,5),
                       "extra_heat_removed_from_rest_of_body_w":remaining_body,"whole_body_extra_net_heat_removed_w":round(output,5),
                       "observed_absorption_increment_from_phase_change_w_vs_spent":extra_latent if ready else 0.,
                       "input_electric_power_w":electric if ready else 0.,
                       "cold_side_device_load_w":cold_side if ready else 0.,
                       "warm_side_gross_heat_rejection_w":electric+cold_side if ready else 0.,
                       "powered_heat_pump_observed":true_heat_pumping,"vapor_compression_cycle_verified":compressor,
                       "air_forced_through_loaded_contact_layer":integrated and case!="latent_storage_without_contact_layer_air",
                       "integrated_in_chair":integrated,"real_occupied_measurement_complete":ready,
                       "humidity_condensate_and_rejected_heat_accounted":condensate_accounted,
                       "separate_metered_reset_and_next_day_reuse_verified":latent and case!="latent_material_reset_is_not_witnessed"}


def fixtures():
    climates,summaries,examples=[],[],[]
    for case in CASES:
        data=list(originals(case))
        scores=[]
        for t,rh in CLIMATES:
            relevant=[x for x in data if x["original_room_c"]==t and x["original_room_rh_percent"]==rh]
            replicate_means=[]
            for i in range(8):
                r=[x for x in relevant if x["original_replicate"]==i]
                replicate_means.append(mean(x["whole_body_extra_net_heat_removed_w"] for x in r))
            net=mean(replicate_means)
            # One-sided t .95 at seven degrees of freedom. A real study needs independently assigned replicates.
            net_lower=net-1.895*stdev(replicate_means)/len(replicate_means)**.5
            physical=min(replicate_means)>=10 and net_lower>=10 and all(x["real_occupied_measurement_complete"] and
                                          x["humidity_condensate_and_rejected_heat_accounted"] for x in relevant)
            integrated=all(x["integrated_in_chair"] for x in relevant)
            air=physical and all(x["powered_heat_pump_observed"] and
                                x["occupant_side_flow_weighted_air_kelvin_below_room"]!="" and
                                float(x["occupant_side_flow_weighted_air_kelvin_below_room"])>=2 and
                                x["occupant_side_seat_flow_litre_s"]+x["occupant_side_back_flow_litre_s"]>=3 for x in relevant)
            latent=physical and integrated and all(
                x["observed_absorption_increment_from_phase_change_w_vs_spent"]>0 and
                x["separate_metered_reset_and_next_day_reuse_verified"] for x in relevant)
            joint_pcm=latent and all(x["air_forced_through_loaded_contact_layer"] for x in relevant)
            results={"case":case,"original_room_c":t,"original_room_rh_percent":rh,"replicate_originals":8,"minutes_per_original":60,
                     "mean_whole_occupant_additional_watts":round(net,6),"minimum_original_run_mean_watts":round(min(replicate_means),6),"independent_one_sided_95_lower_watts":round(net_lower,6),
                     "loaded_physical_effect_supported":physical,"integrated_physical_cooling":physical and integrated,
                     "measured_subambient_air_with_full_flow_and_heat_effect":air,"integrated_true_air_conditioning":air and integrated,
                     "integrated_vapor_compression":air and integrated and all(x["vapor_compression_cycle_verified"] for x in relevant),
                     "independently_verified_latent_storage_bench":latent,"integrated_airflow_and_latent_in_same_original":joint_pcm}
            climates.append(results)
            scores.append(results)
            examples.extend(x for x in relevant if x["original_replicate"]==0 and x["minute_in_60_minute_scored_interval"] in (0,10,19,20,43,44,59))
        rule={"case":case}
        for metric in ("loaded_physical_effect_supported","integrated_physical_cooling","measured_subambient_air_with_full_flow_and_heat_effect","integrated_true_air_conditioning",
                       "integrated_vapor_compression","independently_verified_latent_storage_bench","integrated_airflow_and_latent_in_same_original"):
            rule[metric+"_both_climates"]=all(x[metric] for x in scores)
        summaries.append(rule)
    return {"thermal_climate_gates":climates,"thermal_original_examples":examples,"thermal_scope_gates":summaries}


def main():
    from csv import DictWriter
    from pathlib import Path

    dest=Path(__file__).resolve().parent/"projections"
    dest.mkdir(exist_ok=True)
    for name,rows in fixtures().items():
        with (dest/(name+".csv")).open("w",encoding="utf-8",newline="") as f:
            writer=DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__=="__main__":
    main()
