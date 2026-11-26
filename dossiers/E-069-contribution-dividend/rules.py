"""Synthetic cases and original proposal, authority and recipient gates."""

from math import floor


def inherited(definitions):
    result = {}
    for name, changes in definitions.items():
        result[name] = {**result.get(changes.get("inherit"), {}), **changes}
    return result


def apportion(total, weights):
    value = sum(weights.values())
    quotas = {name: divmod(total * share, value) for name, share in weights.items()}
    apportioned = {name: whole for name, (whole, remainder) in quotas.items()}
    order = sorted(weights, key=lambda name: quotas[name][1], reverse=True)
    for name in order[:total - sum(apportioned.values())]:
        apportioned[name] += 1
    return apportioned


def outcomes(settings, areas):
    divisions, territory = list(areas)[:9], list(areas)[9:]
    threshold = settings["threshold_2025"]
    profiles, geographic, summary = [], [], []
    for name, case in inherited(settings["scenarios"]).items():
        local_profiles = []
        for p in settings["cohort_profiles"]:
            if len(p["cash_months"]) != len(set(p["cash_months"])):
                raise ValueError("Months must be distinct on the original record.")
            paid = set(p["cash_months"])
            adjusted_delta = min(p["cash_delta_2025"], case["cash_delta_2025"])
            material = adjusted_delta >= threshold and bool(paid & set(p["supplement_months"]))
            counts = round(p["people"] * case["volume_factor"])
            qualifies = len(paid) >= 9 and material and case["authority"] == "enacted"
            row = {
                "case": name, "profile": p["profile"], "distinct_people_initial": counts,
                "distinct_original_cash_months": len(paid), "month_ordinals_paid": "/".join(str(v) for v in sorted(paid)),
                "effective_formula_change_2025": adjusted_delta if material else 0,
                "qualifying_zero_supplement_base_cash_months": len(paid - set(p["supplement_months"])),
                "unpaid_contribution_changes_amount": p["nonpayroll_affects"] and case.get("verified_nonpayroll", True),
                "qualifying_people_before_audit": counts if qualifies else 0,
            }
            profiles.append(row)
            local_profiles.append(row)
        paid_people = sum(r["qualifying_people_before_audit"] for r in local_profiles)
        weights = {key: val for key, val in areas.items()
                   if key != case.get("missing_division") and not (key in territory and case.get("territories_reported_excluded"))}
        upper = apportion(paid_people, weights)
        lower = apportion(floor(paid_people * case["audited_fraction_lower"]), weights)
        for area in areas:
            geographic.append({
                "case": name, "division_or_territory": area, "territory": area in territory,
                "in_signed_geographic_scope": area in weights, "paid_people_lower": lower.get(area, 0),
                "paid_people_upper": upper.get(area, 0),
            })
        all_divisions = all(div in weights for div in divisions)
        classes = set(case["classes"]) - {"hours_generating_same_earnings"}
        eligible_mix = len(classes) >= 2 and any(c in classes for c in ("informal_care", "civic_mentoring"))
        evidence = case["authority"] in ("hearing_and_cost", "executive_and_cost", "enacted")
        serious = (evidence and all_divisions and eligible_mix and case.get("beyond_payroll_and_low_income", True)
                   and case["policy_population"] >= 25_000_000 and case["cash_delta_2025"] >= threshold)
        if case["authority"] != "enacted":
            upper = lower = {}
        law = serious and case["authority"] == "enacted"
        nonpayroll_confirmed = eligible_mix and any(
            r["qualifying_people_before_audit"] > 0 and r["unpaid_contribution_changes_amount"] for r in local_profiles
        )
        low, high = sum(lower.values()), sum(upper.values())
        delivered = law and nonpayroll_confirmed and low >= 25_000_000 and all(lower.get(div, 0) > 0 for div in divisions)
        unresolved = law and nonpayroll_confirmed and low < 25_000_000 <= high
        targeted = case.get("actual_narrow_receipts", False) and (
            case.get("real_annual_targeted_increase", 0) >= 300
            or case["policy_population"] >= 1.10 * case.get("baseline_targeted_units", float("inf"))
        )
        branch = ("operating" if delivered else "funded_operating_scope_unresolved" if unresolved else "funded_below_scope" if law else
                  "serious_debate" if serious else "narrow_expansion" if targeted else "residual")
        summary.append({
            "case": name, "authority_stage": case["authority"], "scoped_proposal_people": case["policy_population"],
            "unique_qualifying_classes": len(classes), "covers_all_divisions": all_divisions,
            "territorial_exclusion_reported": case.get("territories_reported_excluded", False),
            "qualifying_compared_monthly_real_formula_change": case["cash_delta_2025"],
            "qualifying_affected_people_lower": low, "qualifying_affected_people_upper": high,
            "verified_nonpayroll_changes_own_amount_in_operating_cohort": nonpayroll_confirmed,
            "qualifying_serious_alternative": serious, "qualifying_funded_law": law, "operating_result": delivered,
            "serious_debate_with_flat_share": case.get("flat_share_qualifies", False) and serious,
            "flat_share_concurrent_if_independently_qualified": case.get("flat_share_qualifies", False) and delivered,
            "source_ordered_branch": branch,
        })
    return profiles, geographic, summary


def evidence_fixtures():
    """Unique event IDs are distinct from proof documents and correction attempts."""
    cases = [
        ("same_job_payroll_and_timecard", "A", "earnings", 40, True, ""),
        ("repeat_evidence_same_work", "A", "earnings", 40, True, ""),
        ("nonemployee_verified_care", "B", "informal_care", 55, True, ""),
        ("formal_mentoring", "C", "civic_mentoring", 30, True, ""),
        ("care_without_independent_evidence", "D", "informal_care", 55, False, ""),
        ("fixed_appeal_care_evidence", "D", "informal_care", 55, True, "reasoned_manual_review"),
        ("expense_reimbursement_only", "E", "reimbursement", 70, True, ""),
        ("education_restriction", "F", "education_credit_only", 70, True, ""),
    ]
    paid_activity = set()
    for name, activity, kind, amount, evidence, appeal in cases:
        counted = activity not in paid_activity and evidence and kind in ("earnings", "informal_care", "civic_mentoring")
        if counted:
            paid_activity.add(activity)
        yield {
            "case": name, "original_activity": activity, "class": kind, "material_evidence_verified": evidence,
            "legal_independent_appeal": appeal, "separate_cash_adjustment_2025": amount if counted else 0,
            "new_month_payment_basis": counted,
        }
