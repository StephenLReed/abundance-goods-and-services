"""Synthetic original occupied warmth and independent zone-setting qualification."""

from random import Random
from statistics import mean


CLIMATES=(18,20)
AXES=("seat","back","whole_body")
CASES=("verified_integrated_dual_zone","single_back_zone","short_timer_limits_original_mean",
       "overlooked_total_heat_path","warm_20_degree_scope_only","contact_fault_present",
       "invalid_off_mode_fit_comparison","held_zone_drift_is_masked_by_signed_average",
       "one_selected_zone_changes_too_little")


def original_intervals(case):
    random=Random(76711)
    for climate in CLIMATES:
        for original in range(12):
            process_variation=random.uniform(-.42,.42)
            for minute in range(60):
                seat=6.7+process_variation+random.uniform(-.27,.26)
                back=7.2+process_variation+random.uniform(-.23,.24)
                rest=-.50+random.uniform(-.10,.17)
                if minute<4:
                    seat*=.55
                    back*=.55
                if case=="single_back_zone":
                    seat*=.25
                if case=="short_timer_limits_original_mean" and minute>=15:
                    seat=back=0
                if case=="overlooked_total_heat_path":
                    rest-=4.1
                if case=="warm_20_degree_scope_only" and climate==18:
                    seat,back=seat*.65,back*.72
                valid=case!="invalid_off_mode_fit_comparison" or climate!=18
                safe=case!="contact_fault_present" or minute!=55 or original!=3
                yield {"case":case,"room_c":climate,"original":original,"elapsed_minute_of_full_hour":minute,
                       "room_rh_percent":45,"radiant_temperature_matched":True,
                       "air_speed_and_cover_matched":True,"same_occupied_fit_reference":valid,
                       "independent_contact_temperature_envelope_respected":safe,
                       "reduction_in_seat_body_zone_heat_loss_w":round(seat,6),
                       "reduction_in_back_body_zone_heat_loss_w":round(back,6),
                       "net_reduction_for_rest_of_body_w":round(rest,6),
                       "reduction_in_whole_body_heat_loss_w":round(seat+back+rest,6),
                       "original_warm_up_period":minute<4,"input_power_w":24. if seat>0 or back>0 else 0}


def calorimetry():
    final,comparisons,examples=[],[],[]
    alpha=.05/(len(CLIMATES)*len(AXES))
    for case in CASES:
        measurements=list(original_intervals(case))
        all_pass=True
        for c in CLIMATES:
            cells=[r for r in measurements if r["room_c"]==c]
            metrics=[f"reduction_in_{axis}{'_body_zone' if axis!='whole_body' else ''}_heat_loss_w" for axis in AXES]
            measured=[]
            for original in range(12):
                observations=[r for r in cells if r["original"]==original]
                measured.append(tuple(mean(r[k] for r in observations) for k in metrics))
            random=Random(288719)
            draw=[tuple(mean(v) for v in zip(*random.choices(measured,k=len(measured)))) for _ in range(2499)]
            physical=all(r["same_occupied_fit_reference"] and r["independent_contact_temperature_envelope_respected"] for r in cells)
            for i,(zone,threshold) in enumerate(zip(AXES,(5,5,12))):
                point=mean(row[i] for row in measured)
                lower=sorted(row[i] for row in draw)[int(alpha*len(draw))]
                passed=lower>=threshold and physical
                all_pass=all_pass and passed
                comparisons.append({"case":case,"room_c":c,"zone":zone,"original_replicates":len(measured),
                                    "minutes_per_original":60,"mean_reduction_in_heat_loss_w":round(point,6),
                                    "one_sided_lower_simultaneous_family_95":round(lower,6),"required_lower_w":threshold,
                                    "within_predeclared_scope_and_safety":physical,"gate_passes":passed})
            examples.extend(r for r in cells if r["original"] in (0,3) and r["elapsed_minute_of_full_hour"] in (0,3,4,14,15,54,55,59))
        final.append({"case":case,"family_size":len(CLIMATES)*len(AXES),"both_loaded_zones_and_whole_body_in_both_climates":all_pass})
    return final,comparisons,examples


def separability():
    results=[]
    for case in CASES:
        random=Random(852118)
        for climate in CLIMATES:
            for selected in ("seat","back"):
                measured=[]
                for original in range(18):
                    practical=2.73+random.uniform(-.23,.23)
                    held=.17+random.uniform(-.09,.09)
                    if case=="held_zone_drift_is_masked_by_signed_average" and selected=="seat":
                        held=(.76+random.uniform(-.13,.13))*(-1 if original%2 else 1)
                    if case=="one_selected_zone_changes_too_little" and selected=="back":
                        practical=1.64+random.uniform(-.18,.18)
                    measured.append((practical,held))
                sample=[random.choices(measured,k=len(measured)) for _ in range(1999)]
                alpha=.05/(len(CLIMATES)*2*2)
                lower=sorted(mean(v[0] for v in drawn) for drawn in sample)[int(alpha*len(sample))]
                upper=sorted(mean(abs(v[1]) for v in drawn) for drawn in sample)[int((1-alpha)*len(sample))]
                results.append({"case":case,"room_c":climate,"selected_zone":selected,
                                "other_zone":("back" if selected=="seat" else "seat"),"original_repeated_units":18,
                                "minimum_verified_selected_increment_lower_w":round(lower,6),
                                "other_zone_mean_signed_change_c":round(mean(v[1] for v in measured),6),
                                "other_zone_absolute_change_upper_c":round(upper,6),
                                "meets_selected_and_held_conditions":lower>=2 and upper<=.5})
    return results


def fixtures():
    scope,by_climate,examples=calorimetry()
    settings=separability()
    for item in scope:
        item["separately_selectable_both_zones_both_climates"]=item["both_loaded_zones_and_whole_body_in_both_climates"] and all(
            r["meets_selected_and_held_conditions"] for r in settings if r["case"]==item["case"])
    return {"warmth_scope_gates":scope,"warmth_by_climate_and_zone":by_climate,"warmth_original_examples":examples,
            "separate_zone_scope":settings}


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
