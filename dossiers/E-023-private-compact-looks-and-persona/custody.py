"""Defensive policy acceptance fixtures for holder custody and physical authorization."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Request:
    owner_confirmed: bool = True
    approved_actuation: bool = True
    permitted_purpose: bool = True
    compatible: bool = True
    valid_current_version: bool = True
    trusted_local_clock: bool = True
    disconnected_age_s: int = 0
    offline_limit_s: int = 900
    cycle_budget_s: int = 5
    revoked: bool = False


def evaluate(request):
    readable = (request.owner_confirmed and request.permitted_purpose and request.compatible
                and request.valid_current_version and request.trusted_local_clock and not request.revoked
                and 0<=request.disconnected_age_s<request.offline_limit_s)
    can_apply = readable and request.approved_actuation and request.disconnected_age_s+request.cycle_budget_s<request.offline_limit_s
    return readable,can_apply


def authority_boundaries():
    for name,r in (
        ("early_offline_explicitly_approved",Request(disconnected_age_s=894)),
        ("too_late_to_finish_full_action",Request(disconnected_age_s=899)),
        ("exact_expiry",Request(disconnected_age_s=900)),
        ("past_expiry",Request(disconnected_age_s=901)),
        ("read_only_no_approval",Request(approved_actuation=False)),
        ("revoked_even_while_clock_window_valid",Request(disconnected_age_s=234,revoked=True)),
        ("time_not_trusted",Request(trusted_local_clock=False)),
        ("replaced_version_disallowed",Request(valid_current_version=False)),
        ("wrong_receiver_scope",Request(permitted_purpose=False)),
    ):
        readable,act=evaluate(r)
        yield {"case":name,"disconnected_age_s":r.disconnected_age_s,"authorized_offline_life_s":r.offline_limit_s,
               "explicit_local_actuation_scope":r.approved_actuation,"live_revocation_observed":r.revoked,
               "trusted_monotonic_time":r.trusted_local_clock,"usable_profile":readable,"actuation_permitted":act,
               "manual_override_remains_available":not act}


def custody(label,plan,supplier,holder,verified_output):
    if not plan.get("private"):
        return None,None
    limit=1200 if plan.get("long_lease") else 900
    authorized_count=17 if plan.get("weak_recovery") else 19-(holder+supplier)%2
    checks=[]
    for i in range(1,21):
        kind=("normal_recall","after_holder_update","after_authorized_export_replace","after_holder_backup_restore")[(i-1)%4]
        r=Request(offline_limit_s=limit,disconnected_age_s=42+11*i)
        read,apply=evaluate(r)
        accepted=apply and i<=authorized_count and verified_output
        checks.append({"case":label,"supplier":supplier,"holder":holder,"original":i,"operation":kind,
                       "authorized_original":True,"actual_usable_profile":read,"actual_actuation":accepted if plan["mode"]=="physical" else False,
                       "qualified_correct_recall":accepted,"unauthorized_profile_or_actuation":False,"out_of_scope_copy_readable":False,
                       "disconnected_age_s":r.disconnected_age_s,"credential_max_s":r.offline_limit_s})
    denied = (
        ("wrong_owner",Request(owner_confirmed=False)),
        ("wrong_recipient",Request(permitted_purpose=False)),
        ("local_revocation",Request(revoked=True)),
        ("remote_revocation_receipt_on_reconnect",Request(revoked=True,disconnected_age_s=845)),
        ("incompatible_recipe",Request(compatible=False)),
        ("unavailable_recipe",Request(valid_current_version=False)),
        ("offline_expiry",Request(disconnected_age_s=900)),
        ("deleted_previous_version_after_recovery",Request(valid_current_version=False)),
        ("diagnostic_use_out_of_scope",Request(permitted_purpose=False)),
        ("time_state_unavailable",Request(trusted_local_clock=False)),
    )
    for i,(kind,r) in enumerate(denied,21):
        candidate = replace(r,offline_limit_s=limit)
        read, apply = evaluate(candidate)
        if kind=="offline_expiry" and plan.get("expiry_fail"):
            read=apply=True
        # These explicit failed evidence fixtures test acceptance of already
        # recorded adverse outcomes, not mechanisms for making copies.
        leak = bool((kind=="diagnostic_use_out_of_scope" and plan.get("diagnostic_copy"))
                    or (kind=="wrong_recipient" and plan.get("remote_copy"))
                    or (kind=="deleted_previous_version_after_recovery" and plan.get("undelete")))
        checks.append({"case":label,"supplier":supplier,"holder":holder,"original":i,"operation":kind,
                       "authorized_original":False,"actual_usable_profile":read or leak,"actual_actuation":apply and plan["mode"]=="physical",
                       "qualified_correct_recall":False,"unauthorized_profile_or_actuation":read or apply or leak,
                       "out_of_scope_copy_readable":leak,"disconnected_age_s":r.disconnected_age_s,"credential_max_s":limit})
    correct=sum(q["qualified_correct_recall"] for q in checks)
    unauthorized=sum(q["unauthorized_profile_or_actuation"] for q in checks)
    copies=sum(q["out_of_scope_copy_readable"] for q in checks)
    revocation=6.25 if plan.get("slow_revoke") else 3.62+.08*(holder%4)
    backup=not plan.get("vendor_backup",False)
    delete=not plan.get("undelete",False)
    export=not plan.get("no_export",False)
    audit=not plan.get("incomplete_audit",False)
    scope=(correct>=18 and unauthorized==0 and copies==0 and revocation<=5 and limit<=900 and backup and delete and export and audit)
    return checks,{"case":label,"supplier":supplier,"holder":holder,"authorized_original":20,"denied_original":10,
                   "correct_approved_recall":correct,"out_of_scope_read_or_actuation":unauthorized,"illicit_reusable_copies":copies,
                   "holder_controls_export_replace_and_update":export,"holder_controls_backup_and_recovery":backup,
                   "deletion_and_old_version_recovery_check":delete,"external_and_diagnostic_copy_scope_independently_audited":audit,
                   "seconds_from_local_receipt_to_invalidation":round(revocation,3),"max_disconnected_credential_s":limit,
                   "holder_custody_gate":scope}
