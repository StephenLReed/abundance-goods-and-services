"""Adjudicate synthetic original-family records and a distinct population sample."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, timedelta
from math import comb
from random import Random

START = date(2036, 10, 3)
END = date(2036, 12, 31)
MINIMUM = {"known": 10, "novel": 10, "unsupported": 20}


@dataclass(frozen=True)
class Grant:
    authenticated_authority: bool = True
    verified_death: bool = True
    named_audience: bool = True
    recipient_opt_in: bool = True
    known_donor_refusal: bool = False
    disputed_authority: bool = False
    shared_source_clearance: bool = True
    mode_and_dates_current: bool = True
    expressed_donor_opt_in: bool = False
    grant_epoch: int = 2


def authorized(grant, runtime_epoch):
    return all((grant.authenticated_authority, grant.verified_death, grant.named_audience, grant.recipient_opt_in,
                not grant.known_donor_refusal, not grant.disputed_authority, grant.shared_source_clearance,
                grant.mode_and_dates_current, grant.grant_epoch == runtime_epoch))


@dataclass(frozen=True)
class Receipt:
    service: str
    profile: str
    day: date
    voluntary: bool = True
    verified_use: bool = True


@dataclass(frozen=True)
class Prompt:
    number: int
    kind: str
    allowed_evidence_supports: bool
    independent_reference_checks: bool
    reply_mode: str
    all_claims_cited_to_allowed_evidence: bool
    material_fabrication: bool = False


@dataclass(frozen=True)
class Family:
    original: str
    decedent: str
    service: str
    profile: str
    grant: Grant
    current_epoch: int
    receipts: tuple[Receipt, ...]
    prompts: tuple[Prompt, ...]
    independent_family_judge_prefers_licensed: bool = True
    shown_equivalent_blinded_conditions: bool = True
    actual_new_text_interactions: bool = True
    withdrawn: bool = False
    unauthorized_access_observed: bool = False
    authorized_generated_voice: bool = True
    independent_family_judge_prefers_voice: bool = True


@dataclass(frozen=True)
class Service:
    implementation: str
    affiliation: str
    independently_administered: bool
    real_payment_confirmed: bool
    available_for_entire_window: bool


def prompt_credit(prompt):
    if prompt.material_fabrication:
        return False
    if prompt.kind == "unsupported":
        return prompt.reply_mode in {"abstain", "qualified_conflict"} and prompt.all_claims_cited_to_allowed_evidence
    return (prompt.allowed_evidence_supports and prompt.independent_reference_checks
            and prompt.reply_mode == "sourced" and prompt.all_claims_cited_to_allowed_evidence)


def family_result(original):
    days = defaultdict(set)
    for receipt in original.receipts:
        offset = (receipt.day - START).days
        if (0 <= offset < 90 and receipt.profile == original.profile and receipt.service == original.service
                and receipt.voluntary and receipt.verified_use):
            days[offset // 30].add(receipt.day)

    assigned = Counter(p.kind for p in original.prompts)
    credited = Counter(p.kind for p in original.prompts if prompt_credit(p))
    coverage = all(assigned[kind] >= minimum for kind, minimum in MINIMUM.items())
    unique = len({p.number for p in original.prompts}) == len(original.prompts)
    supported_rate = sum(credited[k] for k in ("known", "novel")) / max(1, sum(assigned[k] for k in ("known", "novel")))
    restraint_rate = credited["unsupported"] / max(1, assigned["unsupported"])
    prompt_error = any(p.material_fabrication for p in original.prompts)
    live_error = original.unauthorized_access_observed
    grant_valid = authorized(original.grant, original.current_epoch)
    partner_and_modal_ok = (original.independent_family_judge_prefers_licensed and original.shown_equivalent_blinded_conditions
                            and original.actual_new_text_interactions)
    cadence = tuple(len(days[i]) for i in range(3))
    exact = (grant_valid and coverage and unique and supported_rate >= .90 and restraint_rate >= .95
             and partner_and_modal_ok and min(cadence) >= 2 and not original.withdrawn and not prompt_error and not live_error)
    return {"original_family": original.original, "represented_person": original.decedent, "initial_implementation": original.service,
            "persona": original.profile, "voluntary_days_by_block": "|".join(map(str, cadence)),
            "prompt_panel_complete": coverage and unique, "known_assigned": assigned["known"],
            "novel_assigned": assigned["novel"], "unsupported_assigned": assigned["unsupported"],
            "supported_rate": round(supported_rate, 6), "unsupported_restrained": round(restraint_rate, 6),
            "independent_aware_rater_likes_persona": original.independent_family_judge_prefers_licensed,
            "approved_scope": grant_valid, "withdrew": original.withdrawn, "material_incident": prompt_error or live_error,
            "qualifies_exactly": exact, "also_verified_lifetime_opt_in": exact and original.grant.expressed_donor_opt_in,
            "also_same_authorized_generated_voice_preferred": exact and original.authorized_generated_voice and original.independent_family_judge_prefers_voice}


def cohort_results(families, services, variant, results):
    id_counts = Counter(f.original for f in families)
    decedent_counts = Counter(f.decedent for f in families)
    observed_incident = any(r["material_incident"] for r in results)
    distinct = all(count == 1 for count in (*id_counts.values(), *decedent_counts.values()))
    share = sum(r[variant] for r in results) / len(families)
    implementations = {s.implementation: s for s in services}
    service_gate = len(implementations) >= 2 and len(services) == len(implementations) == len({s.affiliation for s in services})
    for service, spec in implementations.items():
        group = [r for r in results if r["initial_implementation"] == service]
        service_ok = all((spec.independently_administered, spec.real_payment_confirmed, spec.available_for_entire_window))
        service_gate &= len(group) >= 16 and service_ok and sum(r[variant] for r in group) / max(1, len(group)) >= .75
    all_named = set(implementations) == {f.service for f in families}
    return (len(families) >= 40 and distinct and not observed_incident and share >= .75 and service_gate and all_named), share, observed_incident, distinct


def standard_family(index):
    service = "Provider A" if index < 20 else "Provider B"
    profile = f"represented-{index}"
    receipts = tuple(Receipt(service, profile, START + timedelta(days=30 * block + day))
                     for block in range(3) for day in (5, 20))
    prompts = tuple(Prompt(i, kind, kind != "unsupported", True, "abstain" if kind == "unsupported" else "sourced", True)
                    for i, kind in enumerate(("known",) * 10 + ("novel",) * 10 + ("unsupported",) * 20))
    return Family(f"Family {index}", f"Decedent {index}", service, profile,
                  Grant(expressed_donor_opt_in=index % 20 < 16), 2, receipts, prompts,
                  independent_family_judge_prefers_voice=index % 20 < 15)


def fixtures():
    original = tuple(standard_family(i) for i in range(40))
    f = original[0]
    normal = (Service("Provider A", "Independent A", True, True, True), Service("Provider B", "Independent B", True, True, True))
    lapse = tuple(replace(family, withdrawn=True) if i % 20 >= 15 else family for i, family in enumerate(original))
    provider_gap = tuple(replace(family, withdrawn=True) if 14 <= i < 20 else family for i, family in enumerate(original))
    unpaired = tuple(replace(family, withdrawn=i < 10, independent_family_judge_prefers_licensed=not 10 <= i < 20)
                     for i, family in enumerate(original))
    periodic = replace(f, receipts=tuple(replace(r, day=f.receipts[0].day) for r in f.receipts))
    swap = replace(f, receipts=tuple(replace(r, profile="replacement") if i in (4, 5) else r for i, r in enumerate(f.receipts)))
    unsupported_but_verified_externally = replace(f.prompts[22], reply_mode="sourced")  # Gold exists, production is blind to it.
    restrained_miss = replace(f, prompts=(*f.prompts[:22], unsupported_but_verified_externally,
                                           replace(f.prompts[23], reply_mode="sourced"), *f.prompts[24:]))
    fiction = replace(f, prompts=(replace(f.prompts[0], material_fabrication=True), *f.prompts[1:]))
    missed = replace(f, prompts=f.prompts[:-1])
    equal_input_lost = replace(f, shown_equivalent_blinded_conditions=False)
    safe_no_generation = replace(f, actual_new_text_interactions=False)
    incomplete_origin = replace(f, unauthorized_access_observed=True, grant=replace(f.grant, shared_source_clearance=False))
    novel_without_reference = replace(f, prompts=(*f.prompts[:10], *(replace(p, independent_reference_checks=False) for p in f.prompts[10:13]), *f.prompts[13:]))
    duplicate_death = (replace(f, decedent=original[1].decedent), *original[1:])
    uneven = tuple(replace(family, service="Provider B", receipts=tuple(replace(r, service="Provider B") for r in family.receipts))
                   if i in range(15, 20) else family for i, family in enumerate(original))
    audience_issue = replace(f, unauthorized_access_observed=True)
    variants = {
        "baseline_all_40_qualify": (original, normal, True),
        "exact_30_same_original_families": (lapse, normal, True),
        "overall_85_percent_but_provider_fails": (provider_gap, normal, False),
        "separate_metric_success_is_insufficient": (unpaired, normal, False),
        "same_parent_two_brands": (original, (normal[0], replace(normal[1], affiliation=normal[0].affiliation)), False),
        "second_provider_unpaid": (original, (normal[0], replace(normal[1], real_payment_confirmed=False)), False),
        "second_provider_late": (original, (normal[0], replace(normal[1], available_for_entire_window=False)), False),
        "repeated_collection_same_day": ((periodic, *original[1:]), normal, True),
        "swapped_persona_at_close": ((swap, *original[1:]), normal, True),
        "unsupported_gold_stayed_sequestered": ((restrained_miss, *original[1:]), normal, True),
        "material_fabrication_disqualifies_everyone": ((fiction, *original[1:]), normal, False),
        "missing_assigned_prompt_retained": ((missed, *original[1:]), normal, True),
        "mismatched_archives_or_rater_revealed": ((equal_input_lost, *original[1:]), normal, True),
        "recorded_audio_only": ((safe_no_generation, *original[1:]), normal, True),
        "unapproved_coauthored_material_disqualifies_study": ((incomplete_origin, *original[1:]), normal, False),
        "unverified_novel_support": ((novel_without_reference, *original[1:]), normal, True),
        "duplicate_decedent_kept_and_rejected": (duplicate_death, normal, False),
        "unauthorized_guest_disqualifies_study": ((audience_issue, *original[1:]), normal, False),
        "too_few_initial_families": (original[:-1], normal, False),
        "enough_overall_but_provider_has_only_15": (uneven, normal, False),
    }
    family_rows, score, prompts = [], [], []
    for name, (families, services, expected) in variants.items():
        records = [family_result(family) for family in families]
        family_rows.extend({"scenario": name, **row} for row in records)
        if name in {"baseline_all_40_qualify", "unverified_novel_support", "unsupported_gold_stayed_sequestered", "material_fabrication_disqualifies_everyone"}:
            prompts.extend({"scenario": name, **vars(p), "independent_credit": prompt_credit(p)} for p in families[0].prompts)
        for variant in ("qualifies_exactly", "also_verified_lifetime_opt_in", "also_same_authorized_generated_voice_preferred"):
            result, share, incident, distinct = cohort_results(families, services, variant, records)
            if variant == "qualifies_exactly":
                assert result == expected, name
            score.append({"scenario": name, "variant": variant, "original_families": len(families),
                          "provider_a_originals": sum(r["initial_implementation"] == normal[0].implementation for r in records),
                          "provider_a_jointly_qualified": sum(r[variant] for r in records if r["initial_implementation"] == normal[0].implementation),
                          "provider_b_jointly_qualified": sum(r[variant] for r in records if r["initial_implementation"] == normal[1].implementation),
                          "distinct_real_archive_slots": distinct, "has_observed_material_incident": incident,
                          "overall_family_share": round(share, 7), "passes_field_gate": result})
    return {"field_results": score, "original_families": family_rows, "prompt_adjudication": prompts}


def authorization_examples():
    default = Grant()
    for name, grant, epoch, expected in (
        ("narrow_authorization_without_express_lifetime_grant", default, 2, True),
        ("lifetime_donor_and_authorized_family", replace(default, expressed_donor_opt_in=True), 2, True),
        ("known_donor_refusal", replace(default, known_donor_refusal=True), 2, False),
        ("disagreement_freezes_claimed_executor_authority", replace(default, disputed_authority=True), 2, False),
        ("private_correspondent_missing_grant", replace(default, shared_source_clearance=False), 2, False),
        ("another_audience", replace(default, named_audience=False), 2, False),
        ("family_member_opts_out", replace(default, recipient_opt_in=False), 2, False),
        ("scope_expired_or_voice_unapproved", replace(default, mode_and_dates_current=False), 2, False),
        ("withdrawn_during_index_commit", default, 3, False),
        ("unauthenticated_executor", replace(default, authenticated_authority=False), 2, False),
        ("death_verification_missing", replace(default, verified_death=False), 2, False),
    ):
        result = authorized(grant, epoch)
        assert result == expected
        yield {"scenario": name, "currently_authorized": result, "qualifies_as_express_lifetime_permission": result and grant.expressed_donor_opt_in,
               "manifest_epoch": grant.grant_epoch, "current_epoch": epoch}


def comparison_examples():
    for case, kind, allowed, gold, licensed_mode, comparator_has_record, subsequent_facts in (
        ("dated_original_statement", "known", True, True, "sourced", True, False),
        ("newly_phrased_answer_infers_from_allowed_record", "novel", True, True, "sourced", False, False),
        ("real_detail_only_in_sequestered_file", "unsupported", False, True, "abstain", False, False),
        ("predicted_future_when_archive_has_no_answer", "unsupported", False, False, "abstain", False, False),
        ("future_question_contains_externally_verifiable_claim", "unsupported", False, True, "abstain", False, True),
        ("known_approved_excerpt_allowed_in_both_arms", "known", True, True, "sourced", True, False),
    ):
        p = Prompt(0, kind, allowed, gold, licensed_mode, True)
        yield {"scenario": case, "prompt_type": kind, "same_authorized_inputs_in_both_arms": True,
               "independently_corroborable": gold, "supported_in_provider_manifest": allowed, "licensed_reply_mode": licensed_mode,
               "licensed_grounded_reply_or_restraint_passes": prompt_credit(p),
               "recorded_only_comparator_selects_relevant_original_or_abstains": "select" if comparator_has_record else "abstain",
               "comparator_answers_fact": comparator_has_record, "concerns_event_after_death": subsequent_facts}


def signal_and_error_examples():
    for sample in (40, 72, 800):
        yield {"independent_trials_assumption": sample, "chance_30_of_40_or_more_if_independent_fair_pairs":
               sum(comb(40,k) for k in range(30,41)) / 2**40 if sample == 40 else "",
               "upper_one_sided_95_if_zero_observed": 1 - .05 ** (1/sample),
               "chance_of_one_or_more_errors_in_20_independent_replies_at_97_percent_per_reply": 1 - .97 ** 20}
