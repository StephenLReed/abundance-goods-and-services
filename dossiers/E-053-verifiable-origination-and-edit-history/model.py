"""Model E-053 national coverage and ten-year economics in 2026 dollars."""

import argparse
import json
from math import ceil, prod, sqrt
from pathlib import Path
from statistics import NormalDist
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import simulate, write_rows


def independent_sample_bound(rate, sample_size=1000, classes=3):
    z = NormalDist().inv_cdf(1 - 0.05 / classes)
    variance = rate * (1 - rate) / sample_size + z**2 / (4 * sample_size**2)
    return (rate + z**2 / (2 * sample_size) - z * sqrt(variance)) / (1 + z**2 / sample_size)


def coverage(config, label):
    rates = config["national_cases"][label]
    result = {
        kind: (terms["annual_us_units"], prod(rates[kind]))
        for kind, terms in config["classes"].items()
    }
    video_count, video_pass = result["video"]
    audio_count, audio_pass = result["audio"]
    recording_count = video_count + audio_count
    result["recordings"] = (
        recording_count, (video_pass * video_count + audio_pass * audio_count) / recording_count,
    )
    return result


def high_payer_target(config, offer):
    if "depicted_high_us_payer_target" in offer:
        return offer["depicted_high_us_payer_target"]
    footprint = coverage(config, "depicted_high")
    needs = []
    for kind, share in offer["depicted_high_vendor_shares"].items():
        units, rate = footprint[kind]
        needs.append(ceil(units * rate * share / offer["verified_units_per_us_account"][kind]))
    return max(needs)


def case_sales(config, offer, label):
    case = config["enterprise_cases"][label]
    plan = offer["central_us_new"]
    years_to_target = config["resolution_year"] - config["term"]["first_year"] + 1
    if label == "depicted_high":
        survivors = sum(n * (1 - case["churn"]) ** (years_to_target - yr)
                        for yr, n in enumerate(plan[:years_to_target], 1))
        multiplier = high_payer_target(config, offer) / survivors
        us_new = [ceil(n * multiplier) for n in plan]
    else:
        us_new = [round(n * case["new_account_multiplier"]) for n in plan]
    if label == "robotics_delay":
        for yr in range(years_to_target, min(years_to_target + 3, len(us_new) + 1)):
            us_new[yr - 1] = round(us_new[yr - 1] * (1 - offer["robot_dependent_new_account_fraction"]))
    export_new = [
        round(n * offer["export_new_fraction_of_us"]) if yr >= offer["export_open_year"] else 0
        for yr, n in enumerate(us_new, 1)
    ]
    return us_new, export_new


def report(config, groups):
    text = [
        "# E-053 coverage and financial replay",
        "",
        "2031 is the illustrative first operating year. All dollar amounts are constant 2026 U.S. dollars.",
        "The national cases and the vendor or sponsor cases use different denominators.",
        "",
        "## National use at the 2036 resolution",
        "",
        "| Case | Images | Video | Audio | Pooled recordings | Log stream-months |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    scope = ("images", "video", "audio", "recordings", "log_stream_months")
    for label in config["national_cases"]:
        sizes = coverage(config, label)
        columns = [f"{sizes[k][1]:.1%} ({sizes[k][0] * sizes[k][1] / 1e6:,.2f}m)" for k in scope]
        text.append(f"| {label} | " + " | ".join(columns) + " |")
    lower = independent_sample_bound(coverage(config, "depicted_high")["images"][1])
    assert lower >= config["depicted_high_lower_bound_target"]
    text.extend([
        "",
        f"At 1,000 independent effective observations per main class, the illustrative high point rate gives a",
        f"Bonferroni Wilson lower bound of {lower:.1%}. Use the original clustered sample for actual adjudication.",
        "The coverage volumes use assumed sizing denominators rather than observed national counts.",
        "",
        "## Ten-year vendor or funded service results",
        "",
        "| Offer | Case | 2036 U.S. accounts | Y10 U.S. / non-U.S. accounts | Y10 revenue or funding, $m | Y10 variable cost, $m | Y10 fixed cash cost, $m | Peak cash deficit, $m | Ten-year NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    date = config["resolution_year"]
    for (name, label), rows in groups.items():
        y6 = next(row for row in rows if row["calendar_year"] == date)
        last = rows[-1]
        revenue = last["revenue_us"] + last["revenue_non_us"]
        text.append(
            f"| {name} | {label} | {y6['us_active_end']:,} | "
            f"{last['us_active_end']:,} / {last['non_us_active_end']:,} | {revenue/1e6:,.2f} | "
            f"{last['variable_cash_cost']/1e6:,.2f} | {last['fixed_cash_opex']/1e6:,.2f} | "
            f"{last['peak_cash_deficit']/1e6:,.2f} | {last['npv_including_year_zero']/1e6:,.2f} |"
        )
    return "\n".join(text) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    config = json.loads((HERE / "assumptions.json").read_text())
    groups = {}
    for offer, terms in config["offers"].items():
        for label, case in config["enterprise_cases"].items():
            sales = case_sales(config, terms, label)
            groups[(offer, label)] = list(simulate(config["term"], terms, case, *sales))
    rows = [
        {"offer": offer, "case": label, **row}
        for (offer, label), group in groups.items() for row in group
    ]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(report(config, groups))


if __name__ == "__main__":
    main()
