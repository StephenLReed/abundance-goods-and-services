"""Measure practical cash routes and verified uses on a paid-person denominator."""

from datetime import date
from math import sqrt

USES = ("save", "gift", "human_purchase")
CUTOFF = date(2036, 9, 30)


def inherited(spec):
    result = {}
    for name, updates in spec.items():
        result[name] = {**result.get(updates.get("inherit"), {}), **updates}
    return result


def wilson_lower(observed, total):
    if not total:
        return 0.0
    z = 1.6448536269514722
    p = observed / total
    return max(0, (p + z*z/(2*total) - z*sqrt((p*(1-p) + z*z/(4*total))/total))/(1 + z*z/total))


def evaluate(settings, payment_groups, payment_paths):
    monthly, scores = [], []
    before = {r["scenario"]: r for r in payment_paths}
    for name, case in inherited(settings["cases"]).items():
        paid_months = {}
        channel_index = {}
        route_months = {}
        path = case["payment_path"]
        for row in payment_groups:
            if row["scenario"] != path:
                continue
            owed = int(row["eligible_owed"])
            timely = int(row["full_spendable_by_end"])
            recovered = round((owed - timely) * case["late_full_recovery"])
            paid = timely + recovered
            channel = row["exclusive_channel_stratum"]
            if channel not in channel_index:
                channel_index[channel] = len(channel_index)
            rate = case["fee_free_access"][channel_index[channel]]
            accessible = round(rate * paid)
            month = row["original_month"]
            paid_months[month] = paid_months.get(month, 0) + paid
            route_months[month] = route_months.get(month, 0) + accessible
            monthly.append({
                "case": name, "original_month": month, "stratum": channel, "eligible_owed": owed,
                "paid_on_time": timely, "verified_late_full_recovery_scenario": recovered,
                "successfully_paid_for_e067": paid, "practical_fee_free_route": accessible,
            })
        annual_paid = sum(paid_months.values())
        route_share = sum(route_months.values()) / annual_paid if annual_paid else 0
        max_linked_month = max(paid_months.values(), default=0)
        panel_n = case["sample_size"]
        lower = {}
        shares = {}
        for use, panel, counted in zip(USES, case["verified_panel_uses"], case["verified_exact_counts"], strict=True):
            shares[use] = panel / panel_n if panel_n else ""
            lower[use] = max(counted, int(wilson_lower(panel, panel_n) * max_linked_month))
        seller_groups = {parent for parent, _ in case["sellers"]}
        categories = {category for _, category in case["sellers"]}
        legal = all(case.get(key, True) for key in ("no_expiry", "ordinary_gift_allowed", "unrestricted_use_allowed"))
        legacy = before.get(path, {})
        hypothetical_amount = case.get("synthetic_amount_2025")
        e064 = legacy.get("passes_100") == "True" and case.get("unrestricted_use_allowed", True)
        small_floor = legacy.get("passes_25") == "True" and case.get("unrestricted_use_allowed", True)
        if hypothetical_amount is not None:
            e064 = e064 and hypothetical_amount >= 100
            small_floor = small_floor and hypothetical_amount >= 25
        evidence = case["verify_audit"]
        documented = all(x >= 1000 for x in lower.values()) and len(seller_groups) >= 3 and len(categories) >= 3
        verified_uses = legal and route_share >= .95 and evidence and documented
        qualifies = e064 and verified_uses
        scores.append({
            "case": name, "original_e064_prerequisite": e064, "no_expiry_or_special_clawback_and_ordinary_spending": legal,
            "successfully_paid_original_person_months": annual_paid, "effective_face_value_route_share": round(route_share, 8),
            "lowest_month_route_share": round(min((route_months[m]/p for m, p in paid_months.items()), default=0), 8),
            "comparable_distinct_frame_lower_assumption": max_linked_month, "representative_panel_assumed": panel_n,
            **{f"modeled_panel_{k}_share": round(v, 6) if v != "" else "" for k, v in shares.items()},
            **{f"individual_or_panel_lower_{k}": v if evidence else "" for k, v in lower.items()},
            "independent_parent_seller_groups": len(seller_groups), "distinct_service_categories": len(categories),
            "evidence_available": evidence, "protected_income_and_three_installments": case.get("protected_income_and_three_installments", False),
            "full_e067_pass": qualifies, "protected_e067_pass": qualifies and case.get("protected_income_and_three_installments", False),
            "qualifies_with_25_cash_floor": small_floor and verified_uses,
            "outcome": "passes" if qualifies else "e064_absent_or_cash_incompatible" if not e064 else
                       "unresolved_use_evidence" if not evidence else "limited_or_below_quality_gates",
        })
    return monthly, scores


def complete_month_deadline(start):
    """Midmonth credits need the next three complete calendar months."""
    months_after_january = start.month - 1 + 3 + (start.day != 1)
    return date(start.year + months_after_january // 12, months_after_january % 12 + 1, 1)


def use_fixtures():
    credit = date(2035, 10, 16)
    base = {"credited": credit, "typical_installment_cents": 25000, "trace": "scoped_purpose_link",
            "adult": True, "gift_recipient_adult": True, "gift_recipient_covered_by_share": False,
            "cleared": True, "consideration": False,
            "human_hours_verified": True, "seller_unrelated": True, "amount_cents": 25000,
            "intact_available_cents": 25000, "occurred": date(2036, 2, 1)}
    variations = [
        ("saving_at_first_valid_date", "save", {}),
        ("saving_before_third_complete_month", "save", {"occurred": date(2036, 1, 31)}),
        ("deposit_frozen_on_card_cancellation", "save", {"intact_available_cents": 0}),
        ("gift_paid_to_adult_nonrecipient", "gift", {}),
        ("gift_below_typical_installment", "gift", {"amount_cents": 24999}),
        ("gift_with_return_consideration", "gift", {"consideration": True}),
        ("gift_via_ordinary_move_unknown_origin", "gift", {"trace": "unlinked_general_balance"}),
        ("reversed_gift", "gift", {"cleared": False}),
        ("partial_funding_human_service", "human_purchase", {"amount_cents": 6500, "trace": "verified_consented_timing_and_payment"}),
        ("payment_for_fully_automated_service", "human_purchase", {"human_hours_verified": False}),
        ("purchase_from_related_provider", "human_purchase", {"seller_unrelated": False}),
        ("purchase_after_original_window", "human_purchase", {"occurred": date(2036, 10, 1)}),
    ]
    for name, use, changes in variations:
        evidence = {**base, **changes}
        elapsed = complete_month_deadline(evidence["credited"])
        useful = evidence["trace"] in ("scoped_purpose_link", "verified_consented_timing_and_payment")
        eligible = useful and evidence["cleared"] and evidence["credited"] <= evidence["occurred"] <= CUTOFF
        if use == "save":
            eligible &= evidence["occurred"] >= elapsed and evidence["intact_available_cents"] > 0
        elif use == "gift":
            eligible &= (evidence["adult"] and evidence["gift_recipient_adult"] and not evidence["consideration"]
                         and evidence["amount_cents"] >= evidence["typical_installment_cents"])
        else:
            eligible &= evidence["human_hours_verified"] and evidence["seller_unrelated"] and evidence["amount_cents"] > 0
        yield {"fixture": name, "use": use, **evidence, "three_complete_months_end": elapsed, "qualifies": eligible}
