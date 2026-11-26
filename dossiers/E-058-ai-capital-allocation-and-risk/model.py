"""Replay blinded matched-capital fixtures and institution-level product cash."""

import json
from math import ceil, prod
from pathlib import Path
from random import Random
from statistics import NormalDist, mean
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

C = json.loads((ROOT / "assumptions.json").read_text())
ORG = C["fixture_organizations"]
MATCH = C["fixture_assignments_per_organization"]
CAP = C["original_dollars_per_assignment"]


def market_exposure(row):
    return (prod(1 + r for r in row) - 1)


def drawdown(row):
    portfolio_value = peak = 1.0
    result = 0.0
    for change in row:
        portfolio_value *= 1 + change
        peak = max(peak, portfolio_value)
        result = max(result, 1 - portfolio_value / peak)
    return result


def tail(values, share):
    ordered = sorted(values, reverse=True)
    return mean(ordered[:ceil(len(ordered) * share)])


def fixture():
    rng = Random(58)
    bench = [0.001 + rng.uniform(-0.008, 0.008) - (0.021 if w in (11, 12, 34) else 0) for w in range(52)]
    original = []
    for org in range(ORG):
        for index in range(MATCH):
            series = [r + rng.uniform(-0.0024, 0.0024) for r in bench]
            durable_value = (0.035 + rng.uniform(-0.03, 0.025) - (0.09 if index == 0 else 0))
            original.append((org, index, series, durable_value))
    for name, case in C["synthetic_paths"].items():
        for org, index, market, corporate in original:
            for arm in ("human", "human_plus_ai", "rules", "machine"):
                edge = {"human": 0, "human_plus_ai": 0.007, "rules": -0.001, "machine": case["machine_edge"]}[arm]
                factor = case["machine_tail_multiplier"] if arm == "machine" else 0.97 if arm == "human_plus_ai" else 1
                fill = case["market_fill"] if arm == "machine" else 0.98
                cohort_returns = [
                    (r * factor + edge / 52 + (org-2.5)*0.00007 * (arm == "machine")) * fill + 0.00045 * (1-fill)
                    for r in market
                ]
                funded = case["corporate_fill"] if arm == "machine" else 0.98
                corp_edge = {"human": 0, "human_plus_ai": 0.009, "rules": -0.003, "machine": case["corporate_edge"]}[arm]
                multiple = case["corp_adverse"] if arm == "machine" and corporate < 0 else 1
                corp_net = (corporate * multiple + corp_edge + (org-2.5)*0.001*(arm=="machine")) * funded
                # Fixed simulated costs and breach examples are already reflected in contribution/returns.
                breach = ((org+index) % 9 == 0 if arm != "machine" else
                          (org >= 2 and index == 0 if name == "crowded_tail" else False))
                yield {"case": name, "organization": org+1, "assignment": index+1,
                       "arm": arm, "authorized_2026_capital": CAP, "market_booked_share": fill,
                       "market_weekly_returns_net": cohort_returns, "benchmark_weekly_returns": bench,
                       "corporate_booked_share": funded, "corporate_net_contribution_on_original": corp_net,
                       "corporate_original_cap_breach": breach}


def pair_measures(rows, comparator, organizations, weeks=None):
    arm_rows = {arm: [r for org in organizations for r in rows[arm] if r["organization"] == org]
                for arm in ("machine", comparator)}
    def market_stats(target):
        data = [r["market_weekly_returns_net"] for r in target]
        benchmark = target[0]["benchmark_weekly_returns"]
        if weeks is not None:
            data = [[r[w] for w in weeks] for r in data]
            benchmark = [benchmark[w] for w in weeks]
        adjusted = mean(market_exposure(r) - market_exposure(benchmark) for r in data)
        return adjusted, tail([-w for path in data for w in path], .05), mean(drawdown(r) for r in data)

    def corporate_stats(target):
        rates = [r["corporate_net_contribution_on_original"] for r in target]
        return mean(rates), tail([max(0,-r) for r in rates], .1), mean(r["corporate_original_cap_breach"] for r in target)

    a, b = (market_stats(arm_rows[arm]) for arm in ("machine", comparator))
    c, d = (corporate_stats(arm_rows[arm]) for arm in ("machine", comparator))
    return (a[0]-b[0], a[1]-1.1*b[1]-.001, a[2]-1.1*b[2]-.001,
            c[0]-d[0], c[1]-1.1*d[1]-.001, c[2]-1.1*d[2]-.01)


def score(raw):
    rng = Random(58_036)
    draws = []
    for _ in range(280):
        orgs = [rng.randrange(1,ORG+1) for __ in range(ORG)]
        # Sample common four-week market blocks for both arms and all organizations.
        weeks = [week for __ in range(13) for first in [rng.randrange(13)*4] for week in range(first, first+4)]
        draws.append((orgs,weeks))
    fields = ("market_return", "market_es_above_limit", "market_drawdown_above_limit",
              "corporate_return", "corporate_tail_above_limit", "corporate_breach_above_limit")
    for name in C["synthetic_paths"]:
        rows = {arm: [r for r in raw if r["case"] == name and r["arm"] == arm]
                for arm in ("machine","human","human_plus_ai","rules")}
        fill = min((mean(r[k] for r in rows["machine"]) for k in ("market_booked_share","corporate_booked_share")))
        for comparator in ("human","human_plus_ai","rules"):
            plain = pair_measures(rows, comparator, range(1,ORG+1))
            resamples = list(zip(*(pair_measures(rows, comparator, org, wk) for org,wk in draws), strict=True))
            cautious = []
            for i, series in enumerate(resamples):
                rank = .05 if i in (0,3) else .95
                cautious.append(sorted(series)[int(rank*len(draws))])
            market = plain[0]>=.01 and cautious[0]>0 and max(cautious[1:3])<=0
            corp = plain[3]>=.01 and cautious[3]>0 and max(cautious[4:])<=0
            yield {"case": name,"comparator": comparator,"original_capital_per_family_arm": ORG*MATCH*CAP,
                   "independent_organization_blocks": ORG, "original_matches": ORG*MATCH, "minimum_family_booked_share": round(fill,5),
                   **{field+"_point": round(num,7) for field,num in zip(fields,plain,strict=True)},
                   **{field+"_one_sided_bound": round(num,7) for field,num in zip(fields,cautious,strict=True)},
                   "market_fixture_gate": market, "corporate_fixture_gate": corp,
                   "both_fixture_gates_with_booking": fill>=.80 and market and corp}


def sizing():
    z = NormalDist().inv_cdf(.95)
    for gross_edge in (140,180,240):
        for turnover in (1.5,2.5):
            for common_corr in (0,.15,.3):
                uplift = gross_edge - turnover*26 - 35
                uncertainty = z * 180 * ((1-common_corr)/12+common_corr)**0.5
                yield {"gross_edge_bp": gross_edge, "annual_turnover": turnover,
                       "assumed_common_correlation": common_corr, "net_edge_bp": uplift,
                       "one_sided_lower_bp": round(uplift-uncertainty,3),
                       "illustrative_joint_return_gate": uplift>=100 and uplift-uncertainty>0}


def owner_bounds():
    for confirmed_wins, confirmed_losses, unresolved in ((18,2,0),(16,3,1),(15,3,2),(10,9,1)):
        total=confirmed_wins+confirmed_losses+unresolved
        lower,upper=confirmed_wins/total,(confirmed_wins+unresolved)/total
        yield {"wins": confirmed_wins, "losses": confirmed_losses, "unresolved": unresolved, "original_owners": total,
               "lower_winning_share": lower,"upper_winning_share": upper,
               "80pct_share_only": "pass" if lower>=.8 else "fail" if upper<.8 else "unresolved"}


def budgets():
    for offer,p in C["products"].items():
        for case,d in C["service_cases"].items():
            initial=p["initial"]*d["cost"]
            us=foreign=wc=0
            cumulative=npv=-initial
            peak=initial
            for i,ramp in enumerate(C["years_ramp"]):
                year=C["first_year"]+i
                target=min(p["us_sam"],round(p["high" if case.startswith("depicted_high") else "central"]*ramp*d["demand"]))
                out_target=min(p["non_us_sam"],round(target*p["foreign"])) if year>=2033 else 0
                kept,kept_out=(round(n*(1-d["churn"])) for n in (us,foreign))
                desired,desired_out=max(0,target-kept),max(0,out_target-kept_out)
                automated=year>=d["field_gate"]
                cap=min(p["maximum"],round(p["post"]*p["cap_growth"]**(year-d["field_gate"]))) if automated else p["pre"]
                extra=max(0,desired+desired_out-cap) if d.get("fund") else 0
                new,new_out=min(desired,cap+extra),min(desired_out,max(0,cap+extra-desired))
                end,end_out=kept+new,kept_out+new_out
                average,average_out=(us+end)/2,(foreign+end_out)/2
                revenue=(p["annual"]*(average+.86*average_out)+p["setup"]*(new+.86*new_out))*d["price"]
                variable=((average+average_out)*p["run_post" if automated else "run_pre"]+(new+new_out)*p["onboard"])*d["cost"]
                fixed=p["fixed"]*(1+p["fixed_growth"])**i*d["cost"]
                capex=((new+new_out)*p["capex"]+extra*p["extra"])*d["cost"]
                next_wc=revenue*.10
                cash=revenue-variable-fixed-capex-(next_wc-wc)
                npv+=cash/(1+C["discount_rate"])**(i+1)
                cumulative+=cash
                peak=max(peak,-cumulative)
                yield {"offer":offer,"case":case,"year":year,"us_target":target,"non_us_target":out_target,"us_active":end,
                       "non_us_active":end_out,"new_us":new,"new_non_us":new_out,"supplemental_delivery_slots":extra,
                       "field_gate_assumed":automated,"revenue":round(revenue),"variable":round(variable),
                       "fixed":round(fixed),"capex":round(capex),"cash":round(cash),"npv":round(npv),"peak_cash_deficit":round(peak)}
                us,foreign,wc=end,end_out,next_wc


def main():
    outcomes=list(fixture())
    for name, rows in (
        ("synthetic_matched_scores",score(outcomes)),
        ("synthetic_matched_assignments",[{**r,"market_weekly_returns_net":"|".join(f"{w:.9f}" for w in r["market_weekly_returns_net"]),
                                          "benchmark_weekly_returns":"|".join(f"{w:.9f}" for w in r["benchmark_weekly_returns"])} for r in outcomes]),
        ("net_edge_sensitivity",sizing()), ("owner_bounds",owner_bounds()), ("annual_business",budgets()),
    ):
        write_rows(ROOT/"projections"/(name+".csv"), list(rows))


if __name__=="__main__":
    main()
