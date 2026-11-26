#!/usr/bin/env python3
"""Replay common-control infrastructure, debt cohorts and cash-backed service advances."""
import json
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, D = (A[name] for name in ("term", "source_test", "depiction"))
FIN, STRESS = A["financing"], A["stress"]
CASES = {name: A["cases"].get(case.get("inherit"), {}) | case for name, case in A["cases"].items()}


def recovery(rate, years):
    return rate / (1 - (1 + rate) ** (-years))


@dataclass
class Debt:
    kind: str
    start: int
    principal: float
    annual_payment: float
    coupon: float
    tenor: int
    off_take: int
    named_share: float

    def service(self):
        interest = self.principal * self.coupon
        payment = min(self.principal + interest, self.annual_payment)
        self.principal = max(0, self.principal + interest - payment)
        return payment

    def supported(self, year):
        return self.principal * self.named_share if self.start + self.off_take - year >= G["of_tenor_remaining_years"] else 0


@dataclass
class Asset:
    category: str
    placed: int
    gross_nominal: float
    life: int

    def carrying(self, year):
        return self.gross_nominal * max(0, 1 - (year - self.placed) / self.life)


def issue(kind, outstanding_target, debt, year, named, spread):
    existing = sum(vintage.principal for vintage in debt if vintage.kind == kind)
    volume = max(0, outstanding_target - existing)
    params = FIN[kind]
    if volume > 0:
        coupon = params["coupon"] + spread
        debt.append(Debt(kind, year, volume, volume * recovery(coupon, params["tenor"]), coupon,
                         params["tenor"], params["offtake_term"], named))
    return volume


def rates_for_case(offer_name, case_name, fraction, asset_total):
    offer = A["offers"][offer_name]
    rates = {name: offer[name] * asset_total for name in FIN}
    advance_target = offer["advance"] * asset_total
    if offer_name == "project_secured" and case_name.startswith("depicted"):
        half_customer = 0.5 * D["customer_claims_nom_bn"]
        rates["bond"] = fraction * D["institutional_bonds_nom_bn"]
        rates["customer_loan"] = fraction * half_customer
        rates["equipment"] = fraction * D["other_terrestrial_claims_nom_bn"]
        advance_target = fraction * half_customer
    return rates, advance_target


def simulate(offer_name, case_name):
    offer, case = A["offers"][offer_name], CASES[case_name]
    rows = []
    vintages = []
    debt = []
    advances = []
    previous_fraction = online_fraction = previous_receivables = 0
    equity_cumulative = -offer["foundation_cost"]
    peak_equity = -equity_cumulative
    npv = equity_cumulative
    for step, fraction in enumerate(case["curve"]):
        year = T["first_year"] + step
        deflator = (1 + T["inflation"]) ** (year - 2026)
        affected = case.get("delay") and A["delay"]["first_year"] <= year < A["delay"]["first_year"] + A["delay"]["years"]
        online_fraction += (fraction - previous_fraction) * (A["delay"]["remaining_increment"] if affected else 1)
        previous_fraction = fraction
        new_asset_nominal = 0
        physical_service = case["terminal_asset_nom_bn"] * online_fraction
        values = {}
        for category, klass in A["asset_class"].items():
            target_value = physical_service * offer["controlled_share"] * klass["share"]
            left = sum(asset.carrying(year) for asset in vintages if asset.category == category)
            placement = max(0, target_value - left)
            if placement:
                vintages.append(Asset(category, year, placement, klass["life"]))
            new_asset_nominal += placement
            values[category] = left + placement
        asset_total = sum(values.values())
        rent = max(0, physical_service - asset_total) * offer["cash_rent_on_external_assets"] / deflator
        payment = sum(item.service() for item in debt) / deflator
        targets, advance_target = rates_for_case(offer_name, case_name, online_fraction, asset_total)
        new_loans = 0
        for kind, target in targets.items():
            named_share = offer["named_offtake_share"] if kind in ("bond", "customer_loan") else 0
            new_loans += issue(kind, target, debt, year, named_share, case["spread"])
        future_payment = sum(min(item.principal * (1 + item.coupon), item.annual_payment) for item in debt) / deflator

        runway = T["advance_runoff_years"]
        released = sum(amount / runway for issued, amount in advances if 0 < year - issued <= runway)
        prepaid_remaining = sum(amount * max(0, 1 - (year - issued) / runway) for issued, amount in advances)
        new_advances = max(0, advance_target - prepaid_remaining)
        if new_advances:
            advances.append((year, new_advances))
        prepaid_current = prepaid_remaining + new_advances

        gross_billable = physical_service * case["cash_yield"] / deflator + released / deflator
        cash_receipts = gross_billable - released / deflator
        opex = cash_receipts * case["opex_ratio"] + rent
        reserve = physical_service / deflator * case["reserve_ratio"]
        receivables = cash_receipts * case["receivables_share"]
        cash_after_reserve = cash_receipts - opex - reserve - (receivables - previous_receivables)
        previous_receivables = receivables
        equity_flow = cash_after_reserve - payment + (new_loans + new_advances - new_asset_nominal) / deflator
        equity_cumulative += equity_flow
        peak_equity = max(peak_equity, -equity_cumulative)
        npv += equity_flow / (1 + T["real_discount"]) ** (step + 1)
        balances = {name: sum(v.principal for v in debt if v.kind == name) for name in FIN}
        long_bonds = sum(item.principal for item in debt if item.kind == "bond" and item.tenor >= D["minimum_bond_original_tenor"])
        secured = sum(balances[name] for name in ("bond", "customer_loan", "equipment"))
        supported = sum(item.supported(year) for item in debt)
        assert supported <= secured + 1e-8
        claims = secured + prepaid_current
        dscr = cash_after_reserve / payment if payment else None
        dscr_forward = cash_after_reserve / future_payment if future_payment else None
        score = (
            asset_total >= G["assets_nom_bn"] - 1e-8
            and values["shell"] + values["compute_equipment"] >= G["compute_nom_bn"]
            and values["power"] >= G["power_nom_bn"]
            and secured >= G["secured_nom_bn"] - 1e-8 and supported >= G["long_offtake_backed_nom_bn"]
            and prepaid_current >= G["unused_customer_cash_nom_bn"] - 1e-8 and balances["equipment"] >= G["equipment_nom_bn"]
            and dscr is not None and dscr >= 1.0
        )
        rows.append({
            "offer": offer_name, "case": case_name, "year": year, "eligible_asset_nom_bn": round(asset_total, 6),
            "compute_asset_nom_bn": round(values["shell"] + values["compute_equipment"], 6),
            "power_asset_nom_bn": round(values["power"], 6), "externally_owned_service_assets_nom_bn": round(physical_service - asset_total, 6),
            "secured_principal_nom_bn": round(secured, 6), "supported_five_year_nom_bn": round(supported, 6),
            "institutional_long_bonds_nom_bn": round(long_bonds, 6), "customer_loan_nom_bn": round(balances["customer_loan"], 6),
            "unearned_cash_nom_bn": round(prepaid_current, 6), "equipment_within_secured_nom_bn": round(balances["equipment"], 6),
            "corporate_principal_outside_secured_nom_bn": round(balances["corporate"], 6),
            "terrestrial_claims_nom_bn": round(claims, 6), "prepaid_service_runoff_real_bn": round(released / deflator, 6),
            "book_service_and_power_revenue_real_bn": round(gross_billable, 6), "recurring_cash_receipts_real_bn": round(cash_receipts, 6),
            "cash_opex_real_bn": round(opex, 6), "reserve_allocation_real_bn": round(reserve, 6), "cfads_real_bn": round(cash_after_reserve, 6),
            "operating_cash_debt_service_real_bn": round(payment, 6), "forward_debt_service_real_bn": round(future_payment, 6),
            "scheduled_payment_dscr": round(dscr, 6) if dscr is not None else None,
            "forward_coverage": round(dscr_forward, 6) if dscr_forward is not None else None,
            "coverage_1_25": int(dscr_forward is not None and dscr_forward >= T["minimum_dscr"]),
            "new_drawn_principal_real_bn": round(new_loans / deflator, 6), "new_cash_advances_real_bn": round(new_advances / deflator, 6),
            "new_operating_capex_real_bn": round(new_asset_nominal / deflator, 6),
            "annual_sponsor_cash_real_bn": round(equity_flow, 6), "cumulative_sponsor_cash_real_bn": round(equity_cumulative, 6),
            "peak_sponsor_funding_real_bn": round(peak_equity, 6), "sponsor_cash_npv_to_date_real_bn": round(npv, 6),
            "small_score_arithmetic": int(score), "full_canon_external_fleet_unverified": 1
        })
    return rows


def stress_tests(current):
    nominal_assets = current["eligible_asset_nom_bn"]
    assets_haircut = nominal_assets * (1 - STRESS["asset_haircut"])
    deflator = (1 + T["inflation"]) ** (current["year"] - 2026)
    cash, available, pay = (current[field] for field in ("recurring_cash_receipts_real_bn", "cfads_real_bn", "forward_debt_service_real_bn"))
    price = cash * STRESS["compute_price_cut"] * STRESS["repriced_receipt_share"]
    anchor = cash * STRESS["anchor_loss_share"] * (1 - STRESS["anchor_replaced_share"])
    outage = cash * STRESS["interruption_receipt_share"] + STRESS["repair_cost_real_bn"]
    refi_bn = current["institutional_long_bonds_nom_bn"] / deflator
    coupon = FIN["bond"]["coupon"]
    refi = refi_bn * (recovery(coupon + STRESS["refi_spread"], STRESS["term_years"]) - recovery(coupon, FIN["bond"]["tenor"]))
    for name, shock, extra_debt in (
        ("baseline", 0, 0), ("repricing", price, 0), ("anchor_failure", anchor, 0),
        ("physical_outage", outage, 0), ("refinance_10yr", 0, refi), ("combined", price + anchor + outage, refi)
    ):
        yield {
            "offer": current["offer"], "case": current["case"], "stress": name, "cfads_real_bn": round(available - shock, 4),
            "forward_service_real_bn": round(pay + extra_debt, 4), "coverage": round((available - shock) / (pay + extra_debt), 4),
            "secured_ltv": round(current["secured_principal_nom_bn"] / nominal_assets, 6),
            "secured_ltv_after_haircut": round(current["secured_principal_nom_bn"] / assets_haircut, 6)
        }


def main():
    annual = []
    stressed = []
    lines = [
        "# E-108 finance replay", "",
        "Balance-sheet scoring uses modeled nominal dollars. Operating, funding and net present value columns use real 2026 dollars. Contract and payment rights require external evidence.", "",
        "| Offer | Case | 2036 assets nominal $bn | Secured / prepaid nominal $bn | Forward DSCR | Sponsor funding real $bn | Sponsor NPV real $bn | Small arithmetic screen |",
        "|---|---|---:|---:|---:|---:|---:|---:|"
    ]
    high = None
    for offer_name in A["offers"]:
        for case_name in CASES:
            rows = simulate(offer_name, case_name)
            annual.extend(rows)
            last = rows[-1]
            stressed.extend(stress_tests(last))
            lines.append(
                f"| {offer_name} | {case_name} | {last['eligible_asset_nom_bn']:,.2f} | "
                f"{last['secured_principal_nom_bn']:,.2f} / {last['unearned_cash_nom_bn']:,.2f} | "
                f"{last['forward_coverage']:.2f} | {last['peak_sponsor_funding_real_bn']:,.2f} | "
                f"{last['sponsor_cash_npv_to_date_real_bn']:,.2f} | {last['small_score_arithmetic']} |"
            )
            if offer_name == "project_secured" and case_name == "depicted_high":
                high = last
    assert high["eligible_asset_nom_bn"] == D["target_assets_nom_bn"]
    assert high["institutional_long_bonds_nom_bn"] == D["institutional_bonds_nom_bn"]
    assert high["terrestrial_claims_nom_bn"] == D["target_claims_nom_bn"] - D["external_orbital_claims_nom_bn"]
    assert all(row["equipment_within_secured_nom_bn"] <= row["secured_principal_nom_bn"] for row in annual)
    market = A["market"]
    us_gw = market["us_2030_reference_twh"] * 1000 / (8760 * market["load_fraction"])
    shell_bn = market["financed_shell_asset_nom_bn_per_gw"]
    finance = market["eligible_debt_fraction"]
    fee = market["close_fee_fraction"]
    lines.extend([
        "", f"Compute shell financing TAM proxy uses {us_gw:.1f} GW-equivalent, ${us_gw * shell_bn * finance:.1f}bn of gross potential financing stock, "
        f"or ${us_gw * shell_bn * finance * fee:.2f}bn fee-equivalent on one turnover. The initial {market['regional_serviceable_gw']} GW SAM implies "
        f"${market['regional_serviceable_gw'] * shell_bn * finance:.1f}bn financing volume and ${market['regional_serviceable_gw'] * shell_bn * finance * fee * 1000:.1f}m of close-fee opportunity.",
        "", f"The high integrated stack reaches ${high['terrestrial_claims_nom_bn']:,.0f}bn of scoped claims. "
        f"The externally scoped orbital component would need ${D['external_orbital_claims_nom_bn']:,.0f}bn of separately verified claims for the original ${D['target_claims_nom_bn']:,.0f}bn score.",
        "", "Coverage is a directional affordability test. A current paid record, credible commitment and actual advance cash trail must be independently verified.", ""
    ])
    write_rows(HERE / "projections" / "annual.csv", annual)
    write_rows(HERE / "projections" / "stress.csv", stressed)
    (HERE / "projections" / "summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
