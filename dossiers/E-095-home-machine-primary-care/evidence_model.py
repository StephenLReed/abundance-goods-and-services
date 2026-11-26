"""Clinical evidence and synthetic qualifying encounter checks for home primary care."""

from math import sqrt


def risk_difference_upper(n, new_events, control_events):
    a, b = new_events/n, control_events/n
    difference = a-b
    margin = 1.6448536269514722 * sqrt(1.18 * (a*(1-a)+b*(1-b))/n)
    return difference, difference-margin, difference+margin


def clinical_gates(config):
    studies = config["clinical"]
    for case, variants in studies["variants"].items():
        for pathway, high in studies["high"].items():
            observations = variants.get("override",{}).get(pathway,high)
            missing = pathway in variants.get("drop_replicate",[])
            for j, fitted in enumerate(observations):
                n, outcomes_a, outcomes_b, referrals_a, referrals_b = fitted
                m_out, m_ref = studies["margins"][pathway]
                d_out, l_out, u_out = risk_difference_upper(n,outcomes_a,outcomes_b)
                d_ref, l_ref, u_ref = risk_difference_upper(n,referrals_a,referrals_b)
                if j==1 and missing:
                    status = "unresolved"
                elif l_out>=m_out or l_ref>=m_ref:
                    status = "below"
                elif u_out<m_out and u_ref<m_ref:
                    status = "passes"
                else:
                    status = "unresolved"
                yield {"fixture":case, "pathway":pathway, "independent_stage":"replication" if j else "prospective",
                       "complete_independent_evidence":not (j==1 and missing),"assessed_group_size_per_arm":n,
                       "bad_outcome_difference":round(d_out,7),"bad_outcome_upper95":round(u_out,7),"allowed_outcome_margin":m_out,
                       "late_or_missed_referral_difference":round(d_ref,7),"late_or_missed_referral_upper95":round(u_ref,7),
                       "allowed_referral_margin":m_ref,"evidence":status}


def encounter_receipts():
    examples = {
        "verified_home_initial_disposition": {},
        "self_positions_validated_peripheral":{"self_position":True},
        "caregiver_present_all_otherwise_valid":{"without_caregiver":False},
        "live_clinician_initial_substitute":{"live_for_step":True},
        "onsite_professional_initial_substitute":{"onsite_for_step":True},
        "completed_timely_escalation":{"needs_handoff":True},
        "late_handoff":{"needs_handoff":True,"timely_handoff":False},
        "clinical_handoff_missing":{"needs_handoff":True,"handoff_accepted":False},
        "unavailable_device":{"resolved_action":False},
        "observation_only":{"resolved_action":False},
        "video_only":{"essential_machine_component":False},
        "after_scope_denied":{"authorized":False},
        "procedure_outside_home":{"at_home":False},
        "new_unresolved_algorithm":{"validated":False},
        "abandoned_start":{"resolved_action":False},
        "recovery_active":{"pathway":"recovery","active_care":True},
    }
    base = {"at_home":True,"authorized":True,"validated":True,"essential_machine_component":True,
            "resolved_action":True,"needs_handoff":False,"timely_handoff":True,"handoff_accepted":True,
            "live_for_step":False,"onsite_for_step":False,"pathway":"exam","without_caregiver":True,"self_position":False,"active_care":False}
    for name, changes in examples.items():
        scene = {**base,**changes}
        closed = all(scene[k] for k in ("at_home","authorized","validated","essential_machine_component","resolved_action"))
        closed &= not scene["needs_handoff"] or (scene["timely_handoff"] and scene["handoff_accepted"])
        yield {"episode":name,**scene,"started_in_resource_ledger":True,"eligible_completed":closed,
               "independent_machine_step":closed and not (scene["live_for_step"] or scene["onsite_for_step"])}
