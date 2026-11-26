"""Measure original month completion on unchanged eligibility and economic receipt."""

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

MONTHS = tuple([f"2035-{m:02}" for m in (10, 11, 12)] + [f"2036-{m:02}" for m in range(1, 10)])


def inherited(configuration):
    expanded = {}
    for name, changes in configuration.items():
        expanded[name] = {**expanded.get(changes.get("inherit"), {}), **changes}
    return expanded


def coverage(settings):
    cohort = settings["provisional_cohort"]
    denominator = sum(cohort.values())
    stagger = (1.0, .70, .85, .45, .30, .25, .15, .10, .05, .02, .01, 0)
    monthly, gates = [], []
    for name, scenario in inherited(settings["readiness_paths"]).items():
        qualified = []
        repay = scenario.get("universal_collection_rule", True)
        ordinary = scenario.get("spendable", True)
        evidence = scenario.get("official_settlement_available", True)
        for month, early in zip(MONTHS, stagger):
            total = 0
            for (group, owed), normal_rate in zip(cohort.items(), scenario["rates"], strict=True):
                solved = normal_rate - early * scenario["month_shock"]
                if group == scenario.get("excluded_group") or not ordinary or not repay:
                    solved = 0
                if month == scenario.get("outage_month"):
                    solved *= 1 - scenario["outage_reaches_fraction"]
                realized = int(owed * solved)
                total += realized
                monthly.append({
                    "scenario": name, "original_month": month, "exclusive_channel_stratum": group,
                    "eligible_owed": owed, "full_spendable_by_end": realized, "on_time_fraction": round(realized / owed, 8),
                    "standard_amount_2025": scenario["amount_2025"],
                })
            qualified.append(total / denominator)
        durable = scenario["legal_months_through"] >= "2037-09"
        counts = dict(zip(MONTHS, qualified))
        weakest_month = min(counts, key=counts.get)
        operating_gate = scenario["law"] and ordinary and repay and durable and min(qualified) >= .95 and evidence
        gates.append({
            "scenario": name, "original_months": len(qualified), "original_eligible": denominator,
            "program_standard_2025": scenario["amount_2025"],
            "legal_universal": scenario["law"], "spendable": ordinary, "uniform_grant_rules": repay,
            "renewal_through_sep2037": durable, "settlement_evidence_complete": evidence,
            "lowest_month": weakest_month, "lowest_full_receipt": round(min(qualified), 8),
            "average_monthly_full_receipt": round(sum(qualified) / len(qualified), 8),
            "maximum_owed_not_full_by_month_end": round(denominator * (1 - min(qualified))),
            "months_below_95pct": sum(rate < .95 for rate in qualified),
            "passes_25": operating_gate and scenario["amount_2025"] >= 25,
            "passes_100": operating_gate and scenario["amount_2025"] >= 100,
            "passes_500": operating_gate and scenario["amount_2025"] >= 500,
            "passes_1000": operating_gate and scenario["amount_2025"] >= 1000,
            "resolution": "verified_model_pass" if operating_gate else ("unresolved" if not evidence else "fail"),
        })
    return monthly, gates


@dataclass(frozen=True)
class Posting:
    id: str
    person: str
    owed_month: str
    posted: date
    available_cents: int
    locked_cents: int
    recipient_channel: str


def fixture():
    entitled = [
        ("1", "2035-10", "standard", 10000), ("2", "2035-10", "minor", 10000),
        ("3", "2035-10", "minor", 10000), ("4", "2035-10", "territorial", 10000),
        ("5", "2035-10", "no_address", 10000), ("6", "2035-10", "voluntary_opt_out", 10000),
        ("7", "2035-10", "new_resident", 10000), ("8", "2035-10", "unbanked", 10000),
        ("9", "2035-10", "returned_payment", 10000), ("10", "2035-10", "mostly_locked", 10000),
        ("1", "2035-11", "standard", 10000), ("4", "2035-11", "territorial", 10000)
    ]
    vals = [
        ("A", "1", "2035-10", date(2035, 10, 20), 10000, 0, "bank"),
        ("B1", "2", "2035-10", date(2035, 10, 24), 10000, 0, "custodian-C"),
        ("B2", "3", "2035-10", date(2035, 10, 24), 10000, 0, "custodian-C"),
        ("C", "4", "2035-10", date(2035, 11, 1), 10000, 0, "territorial"),
        ("D", "5", "2035-10", date(2035, 10, 15), 6000, 0, "cash-out"),
        ("D", "5", "2035-10", date(2035, 10, 15), 6000, 0, "cash-out"),
        ("D-early", "5", "2035-10", date(2035, 9, 29), 4000, 0, "cash-out"),
        ("E", "7", "2035-10", date(2035, 10, 30), 3500, 0, "bank"),
        ("F", "7", "2035-10", date(2035, 10, 31), 6500, 0, "bank"),
        ("G", "8", "2035-10", date(2035, 10, 31), 10000, 0, "no_fee_cash-out"),
        ("H1", "9", "2035-10", date(2035, 10, 1), 10000, 0, "returned_bank"),
        ("H2", "9", "2035-10", date(2035, 10, 3), -10000, 0, "returned_bank"),
        ("I", "10", "2035-10", date(2035, 10, 30), 2000, 8000, "custodial_lock"),
        ("J", "1", "2035-11", date(2035, 11, 22), 10000, 0, "bank"),
        ("K", "4", "2035-11", date(2035, 11, 30), 10000, 0, "territorial"),
    ]
    return entitled, [Posting(*row) for row in vals]


def settle(entitlements, postings):
    by_month = defaultdict(list)
    by_id = {}
    for posting in postings:
        if posting.id in by_id and by_id[posting.id] != posting:
            raise ValueError(f"Conflicting versions of settlement {posting.id}")
        if posting.id in by_id:
            continue
        by_id[posting.id] = posting
        by_month[posting.person, posting.owed_month].append(posting)
    owed_ids = set()
    for person, month, group, amount in entitlements:
        year, month_num = (int(value) for value in month.split("-"))
        opened = date(year, month_num, 1)
        cutoff = date(year, month_num, monthrange(year, month_num)[1])
        if (person, month) in owed_ids:
            raise ValueError("Duplicate original entitlement person-month")
        owed_ids.add((person, month))
        observations = by_month[person, month]
        through_close = [item for item in observations if opened <= item.posted <= cutoff]
        available = sum(item.available_cents for item in through_close)
        yield {
            "person": person, "original_month": month, "group": group, "owed_cents": amount,
            "available_cents_through_close": available,
            "locked_cents_through_close": sum(item.locked_cents for item in through_close),
            "early_available_cents": sum(item.available_cents for item in observations if item.posted < opened),
            "late_available_cents": sum(item.available_cents for item in observations if item.posted > cutoff),
            "unique_postings": len(observations), "full_on_time": available >= amount,
        }


def cpi_fixture():
    baseline = Decimal("320")
    for amount, index in (("124.99", "400"), ("125.00", "400"), ("125.00", "405"), ("126.57", "405")):
        index_value = Decimal(index)
        standard = Decimal(amount)
        # Compare before rounding to the public display precision.
        real_amount = standard * baseline / index_value
        yield {
            "illustrative_2025_cpi": baseline, "illustrative_monthly_cpi": index_value,
            "nominal_payment": standard, "real_2025_payment_display": round(real_amount, 4),
            "clears_100_floor": real_amount >= 100,
        }
