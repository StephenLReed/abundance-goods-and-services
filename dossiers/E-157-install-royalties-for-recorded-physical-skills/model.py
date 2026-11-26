"""Replay first-install identity, settlements and four funded delivery models."""

import csv
import json
from math import ceil
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())


def author_sizing():
    for dollars in (0.5, 1.0, 2.5, 5.0):
        for reversal in (0, 0.025, 0.08):
            for trigger_fraction in (0.30, 0.75, 1):
                yield {
                    "author_usd_per_install": dollars, "trigger_fraction": trigger_fraction,
                    "reversal_fraction": reversal, "gross_first_activations_needed_for_40k":
                    ceil(40000 / (dollars * trigger_fraction * (1 - reversal))),
                    "net_author_dollars_on_100_first_activations": round(100 * dollars * trigger_fraction * (1 - reversal), 2),
                }


def fixture_input():
    offer_aliases = {"linen-v1": "linen", "linen-2026-name-v2": "linen", "produce-v1": "produce", "produce-v2": "produce"}

    def event(skill, home, period, offer, *, valid=True, reversal=False, kind="provision"):
        return {
            "canonical_skill": offer_aliases[offer], "declared_skill": skill,
            "catalog_sku": offer, "household": home, "period": period, "kind": kind,
            "eligible": valid, "reversal": reversal,
        }

    for skill in ("linen", "produce"):
        first = skill + "-v1"
        other = "linen-2026-name-v2" if skill == "linen" else "produce-v2"
        for home in range(1, 108):
            period = 1 if home < 62 else 2
            yield event(skill, home, period, first, valid=home != 107)
            if home % 9 == 0:
                yield event(skill, home, period, other)
            if home in (2, 9, 79):
                yield event(skill, home, 2, other, reversal=True, kind="chargeback")
        yield event(skill, 108, 2, other, valid=False, kind="download")
        yield event(skill, 12, 2, other, kind="renewal")


def score_install_triggers(events):
    seen, credited, reversed_once = set(), set(), set()
    calendar_order = sorted(events, key=lambda event: event["period"])
    for event_id, event in enumerate(calendar_order, 1):
        skill, home = event["canonical_skill"], event["household"]
        key = (skill, home)
        first = event["kind"] == "provision" and event["eligible"] and key not in seen
        if first:
            seen.add(key)
        has_trigger = first and (skill == "linen" or home % 2 != 0)
        if has_trigger:
            credited.add(key)
        negative = event["reversal"] and key in credited and key not in reversed_once
        if negative:
            reversed_once.add(key)
        yield {
            "event": event_id, **event, "first_activation": first, "obligation_triggered": has_trigger,
            "debit_cents": 250 if negative else 0, "credit_cents": 250 if has_trigger else 0,
        }


def score_settlements(rows):
    for skill in ("linen", "produce"):
        rows_for_skill = [row for row in rows if row["canonical_skill"] == skill]
        for period in (1, 2):
            group = [row for row in rows_for_skill if row["period"] == period]
            credits, debits = (sum(row[key] for row in group) for key in ("credit_cents", "debit_cents"))
            settled_reference = {
                ("linen", 1): 15250, ("linen", 2): 10500,
                ("produce", 1): 7750, ("produce", 2): 4800,
            }
            recorded_cash = settled_reference[(skill, period)]
            yield {
                "skill": skill, "settlement_period": period,
                "distinct_first_activations": sum(row["first_activation"] for row in group),
                "first_triggers": sum(row["obligation_triggered"] for row in group),
                "uncredited_qualifying_activations": sum(row["first_activation"] and not row["obligation_triggered"] for row in group),
                "author_earned_cents": credits, "author_reversed_cents": debits,
                "net_payment_book_cents": credits - debits, "independent_cash_fixture_cents": recorded_cash,
                "settlement_reconciles": credits - debits == recorded_cash,
            }


def physical_fixture():
    for skill, failed_indices in (("linen", {6, 13, 17}), ("produce", {4, 9, 13, 19})):
        for request in range(1, 21):
            accepted = request not in failed_indices
            failure = ("missed", "rescue", "late")[request % 3]
            yield {
                "skill": skill, "original_order": request, "distinct_household": request,
                "outcome": "accepted" if accepted else failure, "successful_in_original_window": accepted,
            }


def upstream():
    with (ROOT / CONFIG["e156_path"]).open(newline="") as stream:
        return {(r["case"], int(r["year"])): int(r["us_national_active_target"])
                for r in csv.DictReader(stream) if r["offer"] == "tiered_and_queued"}


def annual(e156):
    for name, offer in CONFIG["offers"].items():
        for scenario, case in CONFIG["cases"].items():
            yield from replay(name, offer, scenario, case, e156)


def replay(name, offer, scenario, case, e156):
    available_skills = previous_wc = previous_net = 0
    cumulative_cash = npv = -offer["init"] * case["cost"]
    peak_deficit = -cumulative_cash
    for year in range(CONFIG["first_year"], CONFIG["final_year"] + 1):
        idx = year - CONFIG["first_year"]
        channel = e156[(scenario, year)]
        national_buyers = round(channel * case["attach"])
        national_pairs = round(national_buyers * offer["purchases_per_home"])
        request_us = round(national_pairs * offer["share"])
        export = round(request_us * offer["export_ratio"]) if year >= 2033 else 0
        demand = request_us + export
        auto = year >= case["automate"]
        qualification_limit = offer["pre_skills"]
        if auto:
            additional = offer["auto_skills"] * offer["skill_cap_growth"] ** (year - case["automate"])
            qualification_limit = min(round(additional), offer["max_skills_per_year"])
        retained_skills = round(available_skills * 0.90)
        min_new_for_capacity = ceil(demand / offer["annual_skill_first_activation_slots"]) - retained_skills
        roadmap = min(offer["roadmap_new_releases_at_scale"], ceil(demand / 12000))
        qualified_new = min(qualification_limit, max(offer["pilot_skills"], min_new_for_capacity, roadmap))
        available_skills = retained_skills + qualified_new
        standard_cap = available_skills * offer["annual_skill_first_activation_slots"]
        extra_slots = max(0, demand - standard_cap) if case.get("expand") else 0
        served_us = min(request_us, standard_cap + extra_slots)
        served_export = min(export, standard_cap + extra_slots - served_us)
        activation_total = served_us + served_export
        net = round(activation_total * (1 - case["reversal"]))
        net_discount_equiv = (served_us + served_export * offer["export_price"]) * (1 - case["reversal"])
        usage = 2.7 * net + 0.8 * previous_net
        accepted_use = usage * (0.93 if auto else 0.85)
        represented_share = min(1, activation_total / max(1, demand))
        enterprise_seats = round(channel * offer["share"] * offer["annual_licenses_per_homes"] * represented_share)
        license_revenue = enterprise_seats * offer["annual_license_price"]
        activation_revenue = net_discount_equiv * offer["first_install_price"]
        export_equiv = net_discount_equiv / max(net, 1)
        use_revenue = accepted_use * offer["completion_price"] * export_equiv
        gross_revenue = (activation_revenue + use_revenue + license_revenue) * case["price"]
        channel_deductions = gross_revenue * offer["channel_fraction"]
        author_install = net * offer["author_per_install"]
        authors = (author_install + accepted_use * offer["author_per_use"]
                   + offer["recording_fee"] * qualified_new + license_revenue * case["price"] * offer["author_license_share"])
        validate = offer["validation_after" if auto else "validation_before"] * qualified_new * case["cost"]
        marginal = ((activation_total * offer["setup_support"] + accepted_use * offer["completed_support"])
                    * case["cost"])
        fixed = offer["fixed"] * (1 + offer["fixed_growth"]) ** idx * case["cost"]
        growth_capex = (offer["hardware_test_capex_per_skill"] * qualified_new + extra_slots * offer["external_slot_cost"]) * case["cost"]
        working_capital = gross_revenue * CONFIG["working_capital"]
        cash = (gross_revenue - channel_deductions - authors - marginal - validate - fixed
                - growth_capex - (working_capital - previous_wc))
        cumulative_cash += cash
        npv += cash / (1 + CONFIG["discount"]) ** (idx + 1)
        peak_deficit = max(peak_deficit, -cumulative_cash)
        yield {
            "offer": name, "case": scenario, "year": year, "us_upstream_channel": channel,
            "national_households_first_activating_at_least_one_skill": national_buyers,
            "national_gross_first_household_skill_pairs": national_pairs,
            "seller_us_activations": served_us, "seller_export_activations": served_export,
            "seller_net_activation_pairs": net, "us_unfilled": request_us - served_us, "export_unfilled": export - served_export,
            "qualification_gate_assumed": auto, "accepted_physical_uses_estimate": round(accepted_use),
            "new_qualified_skills": qualified_new, "active_skills": available_skills,
            "standard_first_install_slots": standard_cap, "added_external_slots": extra_slots,
            "gross_revenue": round(gross_revenue), "channel_deductions": round(channel_deductions),
            "author_payment": round(authors), "install_royalties": round(author_install), "direct_support": round(marginal),
            "validation": round(validate), "fixed": round(fixed), "growth_capex": round(growth_capex),
            "working_capital": round(working_capital), "cash_flow": round(cash), "cumulative_cash": round(cumulative_cash),
            "npv": round(npv), "peak_deficit": round(peak_deficit),
            "illustrative_author_a_annual_install_receipts": round(author_install * 0.006),
            "illustrative_author_b_annual_install_receipts": round(author_install * 0.005),
        }
        previous_wc, previous_net = working_capital, net


def main():
    fixture = list(score_install_triggers(fixture_input()))
    for name, records in (
        ("annual", annual(upstream())), ("author_sizing", author_sizing()),
        ("synthetic_ledger", fixture), ("synthetic_settlements", score_settlements(fixture)),
        ("synthetic_physical", physical_fixture()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(records))


if __name__ == "__main__":
    main()
