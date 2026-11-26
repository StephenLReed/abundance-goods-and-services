"""Reconcile dated liability, actual payment, program spending and original gates."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN

END = date(2036, 12, 31)
ORIGINAL_TAX_YEARS = (2034, 2035)
ASSET_CLASSES = ("quoted", "illiquid")


@dataclass(frozen=True)
class FilingYear:
    tax_year: int
    unique_filers: int
    original_total_exposure: int
    original_private_exposure: int
    assessable_quoted_exposure: int
    assessable_private_exposure: int
    same_scope: bool = True


@dataclass(frozen=True)
class FiscalReceipt:
    identity: str
    tax_year: int
    posting: date
    asset_class: str
    gross_posted: int
    refunds: int
    lower_bracket_net: int = 0
    prior_law_cash: int = 0

    @property
    def net(self):
        return self.gross_posted - self.refunds


def posted_2026_dollars(nominal, index_2026, posting_index):
    return int((Decimal(nominal) * Decimal(index_2026) / Decimal(posting_index)).to_integral_value(
        rounding=ROUND_HALF_EVEN
    ))


def deflator_fixture():
    for year, gross, refunds, index in ((2035, 123_000_000, 12_300_000, "123"), (2036, 128_000_000, 19_200_000, "128")):
        yield {
            "posting_year": year,
            "fictional_deflator_2026": 100,
            "fictional_posting_year_deflator": index,
            "nominal_cash": gross,
            "nominal_refund": refunds,
            "cash_2026": posted_2026_dollars(gross, 100, index),
            "refund_2026": posted_2026_dollars(refunds, 100, index),
            "net_2026": posted_2026_dollars(gross - refunds, 100, index),
        }


def evaluate(path, law_year, rate, continuously_operative, universe, receipts, extra_health_spent, *,
             transfer_only=False, statutory_scope_verified=True):
    filings = {year.tax_year: year for year in universe}
    original = [filings.get(year) for year in ORIGINAL_TAX_YEARS]
    same_scope = all(row is not None and row.same_scope for row in original)
    signed = (
        law_year <= 2033 and rate >= .05 and statutory_scope_verified
        and path != "realization_reform" and not transfer_only
    )
    named_cash = [r for r in receipts if r.tax_year in ORIGINAL_TAX_YEARS and r.tax_year <= r.posting.year and r.posting <= END]
    if len({r.identity for r in named_cash}) != len(named_cash):
        raise ValueError("Original fiscal receipts must have unique audited posting IDs.")
    tax_net = sum(r.net for r in named_cash)
    incremental = tax_net - sum(r.prior_law_cash for r in named_cash)
    illiquid = {
        year: sum(r.net for r in named_cash if r.tax_year == year and r.asset_class == "illiquid")
        for year in ORIGINAL_TAX_YEARS
    }
    lower_scope_cash = {
        year: sum(r.lower_bracket_net for r in named_cash if r.tax_year == year) for year in ORIGINAL_TAX_YEARS
    }
    net_coverage = min((
        (row.assessable_quoted_exposure + row.assessable_private_exposure) / row.original_total_exposure
        for row in original if row and row.original_total_exposure
    ), default=0)
    illiquid_coverage = min((
        row.assessable_private_exposure / row.original_private_exposure
        for row in original if row and row.original_private_exposure
    ), default=0)
    quoted_coverage = min((
        row.assessable_quoted_exposure / (row.original_total_exposure - row.original_private_exposure)
        for row in original if row and row.original_total_exposure > row.original_private_exposure
    ), default=0)
    broad_operable = signed and continuously_operative and same_scope and net_coverage >= .75 and illiquid_coverage >= .50
    recurring_operations = continuously_operative and same_scope and all(row.unique_filers >= 100 for row in original)
    broad_collection = broad_operable and recurring_operations and tax_net >= 1_000_000_000 and (
        sum(illiquid.values()) >= 100_000_000 and all(number > 0 for number in illiquid.values())
    )
    return {
        "timely_recurring_statute": signed,
        "in_force_through_2036": continuously_operative,
        "statutory_population_scope": statutory_scope_verified,
        "observed_population_scope": same_scope,
        "minimum_original_filers": min((r.unique_filers for r in original if r), default=0),
        "minimum_original_total_value_coverage": round(net_coverage, 6),
        "minimum_original_illiquid_value_coverage": round(illiquid_coverage, 6),
        "minimum_original_quoted_value_coverage": round(quoted_coverage, 6),
        "original_years_net_posted_by_2036": tax_net,
        "original_years_incremental_vs_prior_law": incremental,
        "illiquid_net_2034_by_end_2036": illiquid[2034],
        "illiquid_net_2035_by_end_2036": illiquid[2035],
        "individual_bracket_positive_both_original_years": all(v > 0 for v in lower_scope_cash.values()),
        "reconciled_incremental_health_disbursement": extra_health_spent,
        "health_disbursement_share_of_posted": round(extra_health_spent / tax_net, 6) if tax_net > 0 else 0,
        "broad_base_live": broad_operable,
        "broad_collection": broad_collection,
        "broad_collection_with_health": broad_collection and extra_health_spent >= .25 * tax_net,
        "tradable_only_alternative": (
            path == "tradable_first" and signed and recurring_operations
            and quoted_coverage >= .75 and tax_net >= 1_000_000_000
        ),
        "realization_alternative": (
            path == "realization_reform" and law_year <= 2033 and statutory_scope_verified
            and recurring_operations and incremental >= 1_000_000_000
        ),
    }


def fixture_scores():
    """Vary one operating condition at a time while preserving the original cash cohorts."""
    filing = [FilingYear(y, 120, 100_000_000_000, 40_000_000_000, 55_000_000_000, 25_000_000_000) for y in ORIGINAL_TAX_YEARS]
    receipts = [
        FiscalReceipt("quoted-2034", 2034, date(2035, 4, 15), "quoted", 510_000_000, 5_000_000, 4_000_000),
        FiscalReceipt("private-2034", 2034, date(2035, 4, 15), "illiquid", 110_000_000, 10_000_000),
        FiscalReceipt("quoted-2035", 2035, date(2036, 4, 15), "quoted", 510_000_000, 5_000_000, 4_000_000),
        FiscalReceipt("private-2035", 2035, date(2036, 4, 15), "illiquid", 110_000_000, 10_000_000),
    ]
    base = {
        "path": "broad_accrual", "law_year": 2033, "rate": .25, "continuously_operative": True,
        "universe": filing, "receipts": receipts, "extra_health_spent": 315_000_000,
    }
    stress = {
        "broad_and_health": {},
        "late_enactment": {"law_year": 2034},
        "late_second_tax_year_cash": {"receipts": [replace(r, posting=date(2037, 1, 1)) if r.tax_year == 2035 else r for r in receipts]},
        "law_blocked_at_close": {"continuously_operative": False},
        "illiquid_refunded_in_one_year": {"receipts": [replace(r, refunds=r.gross_posted) if r.identity == "private-2034" else r for r in receipts]},
        "paper_only": {"receipts": []},
        "large_uncovered_class": {"universe": [replace(r, original_total_exposure=200_000_000_000) for r in filing]},
        "duplicate_filings_excluded": {"universe": [replace(filing[0], unique_filers=99), filing[1]]},
        "replacement_health_accounting": {"extra_health_spent": 0},
        "no_new_bracket_cash_in_one_year": {"receipts": [replace(r, lower_bracket_net=0) if r.tax_year == 2034 else r for r in receipts]},
        "marked_and_collected_tradable_only": {"path": "tradable_first", "universe": [replace(r, assessable_private_exposure=0) for r in filing], "receipts": [r for r in receipts if r.asset_class == "quoted"]},
        "incremental_reform": {"path": "realization_reform", "receipts": [replace(r, prior_law_cash=50_000_000, asset_class="realized") for r in receipts]},
        "reform_with_only_gross_cash": {"path": "realization_reform", "receipts": [replace(r, prior_law_cash=250_000_000, asset_class="realized") for r in receipts]},
        "ordinary_transfer_charge": {"transfer_only": True},
    }
    for name, adjustments in stress.items():
        facts = {**base, **adjustments}
        outcomes = evaluate(**facts)
        yield {
            "case": name, **outcomes,
            "expanded_broad_if_combined_scope_verified": outcomes["broad_collection"] and outcomes["individual_bracket_positive_both_original_years"],
        }
