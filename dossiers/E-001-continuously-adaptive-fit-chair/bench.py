"""Synthetic physical acceptance under separately loaded chair zones."""

from random import Random


ZONES=("seat","back","arms")
PATTERNS=("upright_work","supported_rest","asymmetric_reach")
SETUPS=("loaded_literal_reshape","loaded_independent_stiffness","non_target_geometric_crosstalk",
        "rigid_whole_body_motion","predetermined_motion_despite_changed_load","one_use_pattern_lag",
        "one_supported_zone_improvement_fails","missing_locked_comparison")


def calibrated_geometry(case):
    for zone in ZONES:
        mode="stiffness" if case=="loaded_independent_stiffness" else "local_geometry"
        local_mm=0.16 if mode=="stiffness" else 6.8
        whole_mm=6.9
        non_target_mm=.56
        before_stiffness=160.
        after_stiffness=197. if mode=="stiffness" else 163.
        locked_passive=1.28
        witness_locked=case!="missing_locked_comparison"
        if case=="rigid_whole_body_motion":
            local_mm=.18
            whole_mm=8.2
        if case=="non_target_geometric_crosstalk" and zone=="back":
            non_target_mm=1.57
        enough_shape=local_mm>=5
        enough_stiffness=abs(after_stiffness/before_stiffness-1)>=.15
        isolated=(non_target_mm<.20*local_mm) if mode=="local_geometry" else non_target_mm<=.7
        pass_gate=((enough_shape if mode=="local_geometry" else enough_stiffness)
                   and isolated and witness_locked)
        yield {"case":case,"zone":zone,"registered_target_mode":mode,
               "repeat_controlled_displacement_mm_at_fixed_local_datum":local_mm,
               "whole_chair_or_assembly_displacement_mm":whole_mm,
               "largest_non_target_contact_displacement_mm":non_target_mm,
               "target_stiffness_before_in_fixed_window":before_stiffness,"target_stiffness_after_in_fixed_window":after_stiffness,
               "normalized_change_in_monotonic_stiffness":round(abs(after_stiffness/before_stiffness-1),7),
               "locked_passive_coupling_mm":locked_passive if witness_locked else "",
               "locked_control_observed":witness_locked,"local_mode_and_isolation_pass":pass_gate,
               "literal_loaded_shape_extension_pass":pass_gate and enough_shape}


def original_transitions(case):
    r=Random(524480)
    for zone in ZONES:
        for pattern in PATTERNS:
            for i in range(40):
                seconds=r.uniform(7,22)
                needed_direction=("more_support" if i%2 else "less_support")
                observed_direction=needed_direction
                before_after=round(r.uniform(.35,.78),5)
                delivered=round(r.uniform(.11,.43),5)
                replay_solves=case=="predetermined_motion_despite_changed_load"
                related=not replay_solves
                if i==0:
                    seconds=31.
                if case=="one_use_pattern_lag" and zone=="arms" and pattern=="asymmetric_reach" and i<10:
                    seconds=33.
                if case=="one_supported_zone_improvement_fails" and zone=="seat" and i<11:
                    delivered=before_after+.11
                    observed_direction="unchanged"
                valid=(seconds<=30 and delivered<before_after and needed_direction==observed_direction and related and not replay_solves)
                yield {"case":case,"zone":zone,"original_use_pattern":pattern,"original_transition":i,
                       "command_correlated_to_actual_changed_load":related,"needed_direction":needed_direction,
                       "independently_observed_actual_response":observed_direction,"elapsed_seconds":round(seconds,5),
                       "before_local_support_error":before_after,"after_local_support_error":delivered,
                       "matched_open_loop_replay_falsely_matches":replay_solves,"successful_original":valid}


def fixtures():
    all_calibration,summary,examples,margins=[],[],[],[]
    for case in SETUPS:
        cal=list(calibrated_geometry(case))
        all_calibration.extend(cal)
        transitions=list(original_transitions(case))
        examples.extend(r for r in transitions if int(r["original_transition"])<4)
        all_rate=True
        for family,scopes in (("all",("all",)),("zone",ZONES),("original_use_pattern",PATTERNS)):
            for scope in scopes:
                same=[a for a in transitions if family=="all" or a[family]==scope]
                success=sum(a["successful_original"] for a in same)
                pass_gate=success>=.90*len(same)
                all_rate=all_rate and pass_gate
                margins.append({"case":case,"grouping":family,"scope":scope,"original_held_out_transitions":len(same),
                                "timely_correct_originals":success,"ninety_percent_gate":pass_gate})
        qualifies=all_rate and all(r["local_mode_and_isolation_pass"] for r in cal)
        summary.append({"case":case,"required_zones":len(cal),"all_original_transition_rates_pass":all_rate,
                        "measured_three_zone_loaded_functional_fit":qualifies,
                        "all_three_independent_literal_surfaces_reshape":qualifies and all(
                            r["literal_loaded_shape_extension_pass"] for r in cal)})
    return {"bench_geometry":all_calibration,"bench_scope_gates":summary,"bench_transition_examples":examples,
            "bench_transition_margins":margins}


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
