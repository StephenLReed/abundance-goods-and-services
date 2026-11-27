"""Scenario cash for annual seed premiums and crop services on paid acreage."""


def acre_cash(cases, offers, ramp, *, first_year=2028):
    for case in cases:
        for offer in offers:
            kind = offer["offer"]
            address = case[offer["acres_column"]]
            initial = offer["initial"]
            for variant in ("planned", "staffed", "downside"):
                cumulative = npv = -initial
                peak = initial
                last_wc = 0
                for idx, speed in enumerate(ramp, 1):
                    year = first_year + idx - 1
                    demand = .67 if variant == "downside" else 1
                    domestic = min(offer["us_tam"], round(address * offer["vendor_capture"] * speed * demand))
                    if year < offer["first_selling_year"]:
                        domestic = 0
                    foreign = min(offer["outside_us_tam"], round(domestic * offer["export_ratio"])) if year >= 2034 else 0
                    price = offer["price"] * (.88 if variant == "downside" else 1)
                    receipts = price * (domestic + .88 * foreign)
                    eligible_automation = case["case"] == "high" and year >= (2034 if variant == "planned" else 2037)
                    unit = offer["base_cash_cost"] - (offer["robot_cash_saving"] if eligible_automation else 0)
                    direct = (domestic + foreign) * unit * (1.14 if variant == "downside" else 1)
                    fixed = offer["fixed_cash"] * 1.02**(idx - 1)
                    capex = .06 * receipts
                    wc = .11 * receipts
                    flow = receipts - direct - fixed - capex - (wc - last_wc)
                    last_wc = wc
                    cumulative += flow
                    npv += flow / 1.12**idx
                    peak = max(peak, -cumulative)
                    yield dict(case=case["case"], offer=kind, variant=variant, year=year, us_paid_acres=domestic,
                               export_paid_acres=foreign, us_annual_category_tam=round(offer["us_tam"] * offer["price"]),
                               global_annual_category_tam=round((offer["us_tam"] + .88 * offer["outside_us_tam"]) * offer["price"]),
                               sales_cash=round(receipts), direct_cash=round(direct), fixed_cash=round(fixed), capex=round(capex),
                               cumulative=round(cumulative), npv=round(npv), peak_financing=round(peak))
