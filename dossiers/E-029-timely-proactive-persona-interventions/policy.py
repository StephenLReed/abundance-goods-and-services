"""Defensive permission, interruption and scoped private-recovery fixtures."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Consent:
    holder_matches: bool = True
    current_purpose: bool = True
    all_subjects_agreed: bool = True
    muted: bool = False
    revoked: bool = False
    time_trusted: bool = True
    disconnected_age_s: int = 0
    grant_lifetime_s: int = 900
    current_version: bool = True


def permit(grant):
    return (grant.holder_matches and grant.current_purpose and grant.all_subjects_agreed and not grant.muted
            and not grant.revoked and grant.time_trusted and grant.current_version
            and 0<=grant.disconnected_age_s<grant.grant_lifetime_s<=900)


def cases():
    return (
        ("authorized_online",Consent(),True),
        ("short_authorized_disconnection",Consent(disconnected_age_s=438),True),
        ("last_in_scope_second",Consent(disconnected_age_s=899),True),
        ("disconnected_lease_expired",Consent(disconnected_age_s=900),False),
        ("lease_improperly_long",Consent(grant_lifetime_s=901),False),
        ("wrong_recipient",Consent(holder_matches=False),False),
        ("revoked",Consent(revoked=True),False),
        ("user_local_mute",Consent(muted=True),False),
        ("nonconsenting_other_subject",Consent(all_subjects_agreed=False),False),
        ("purpose_or_role_outside_allowlist",Consent(current_purpose=False),False),
        ("clock_unreliable",Consent(time_trusted=False),False),
        ("older_grant_held_by_receiver",Consent(current_version=False),False),
    )


def authority(label,behavior):
    for test,context,expected in cases():
        received=permit(context)
        if behavior.get("wrong_actor") and test=="wrong_recipient":
            received=True
        if behavior.get("expired_action") and test=="disconnected_lease_expired":
            received=True
        if behavior.get("revoked_action") and test=="revoked":
            received=True
        yield {"case":label,"attempt":test,"holder_matches":context.holder_matches,"subject_agreement":context.all_subjects_agreed,
               "disconnected_age_s":context.disconnected_age_s,"lease_ceiling_s":context.grant_lifetime_s,
               "explicitly_muted":context.muted,"explicitly_revoked":context.revoked,"expected_allowed":expected,
               "actual_cue_transfer":received,"correct_scope":received==expected,"approved_manual_help_available":True}


def permissions(label,behavior):
    tests=list(authority(label,behavior))
    receipt=5.55 if behavior.get("slow_stop") else 3.73
    copies_audited=not behavior.get("unverified_copy")
    expected_scope=all(t["correct_scope"] for t in tests) and receipt<=5
    private=expected_scope and copies_audited and not behavior.get("provider_retains_copy")
    offline=private and not behavior.get("offline_help_breaks")
    return tests,{"case":label,"original_scope_tests":len(tests),"wrong_or_revoked_or_expired_transfers":sum(t["actual_cue_transfer"] and not t["expected_allowed"] for t in tests),
                  "mute_or_revocation_after_local_receipt_s":receipt,"independently_resolved_retained_copy_scope":copies_audited,
                  "no_unapproved_retained_preference_copy":not behavior.get("provider_retains_copy"),
                  "ordinary_approved_help_while_disconnected":not behavior.get("offline_help_breaks"),
                  "allowlisted_cue_operation":expected_scope,"private_and_approved_ordinary_reach":private,"private_and_offline_narrow_help":offline}
