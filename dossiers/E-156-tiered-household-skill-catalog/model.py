"""Replay physical-skill entitlements, specialist scheduling and cash."""

import csv
from heapq import heapify, heappop, heappush
import json
from math import ceil
from pathlib import Path
from random import Random
from statistics import median, quantiles
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())


def waits():
    rng = Random(156)
    days = 14
    arrivals = [(d * 24 + rng.uniform(8, 18), d) for d in range(days) for _ in range(40)]
    for job_hours, lanes, dispatch in ((0.25, 1, 3), (0.5, 1, 3), (1, 1, 3), (0.5, 2, 3), (1, 2, 3), (0.5, 1, 18)):
        lane_availability = [0] * lanes
        heapify(lane_availability)
        for request, (when, day) in enumerate(sorted(arrivals), 1):
            start = max(heappop(lane_availability), when)
            release = start + job_hours
            heappush(lane_availability, release)
            yield {
                "job_hours": job_hours, "lanes": lanes, "downstream_dispatch_hours": dispatch,
                "request": request, "day": day + 1, "request_clock_hour": round(when, 4),
                "allocation_clock_hour": round(start, 4), "release_clock_hour": round(release, 4),
                "resource_wait_hours": round(start - when, 4),
                "positive_wait": start > when,
                "finish_clock_hour": round(release + dispatch, 4),
                "physical_done_in_24h": release + dispatch - when <= 24,
            }


def wait_summary(trials):
    keys = sorted({(row["job_hours"], row["lanes"], row["downstream_dispatch_hours"]) for row in trials})
    for hours, lanes, dispatch in keys:
        subset = [row for row in trials if (row["job_hours"], row["lanes"], row["downstream_dispatch_hours"]) == (hours, lanes, dispatch)]
        durations = [row["resource_wait_hours"] for row in subset]
        n = len(subset)
        yield {
            "job_hours": hours, "lanes": lanes, "downstream_dispatch_hours": dispatch,
            "requests": n, "offered_load": round(40 * hours / (24 * lanes), 4),
            "positive_compute_waits": sum(row["positive_wait"] for row in subset),
            "median_wait_hours": round(median(durations), 3),
            "p95_wait_hours": round(quantiles(durations, n=100)[94], 3),
            "outstanding_compute_at_14_days": sum(row["release_clock_hour"] > 14 * 24 for row in subset),
            "completed_physical_within_24h": sum(row["physical_done_in_24h"] for row in subset),
            "completion_within_24h_fraction": round(sum(row["physical_done_in_24h"] for row in subset) / n, 4),
        }


def audit_example():
    for scenario in ("genuine_queue", "delay_before_eligibility"):
        for track in ("baseline", "premium", "rare"):
            for index in range(30):
                block = index // 10 + 1
                offset = index % 10
                clock = (block - 1) * 720 + 120
                new_release = track == "premium" and block in (1, 2)
                early_availability = clock - 2 if new_release else None
                request = clock + offset * 0.3
                eligible = request
                allocated, resource_release = None, None
                if track == "rare":
                    raw_wait = 0.8 + offset * 0.2 if offset < 6 else 0
                    eligible = request + raw_wait if scenario == "delay_before_eligibility" else request
                    allocated = request + raw_wait
                    resource_release = allocated + 0.5
                completion = (resource_release if allocated is not None else request) + 3
                if offset == 9:
                    completion = clock + 23 if new_release else completion + 28
                task_family = ("fetch", "compatible_move", "linen_sort")[index % 3] if track == "baseline" else "qualified_new_skill" if track == "premium" else "rare_job"
                yield {
                    "fixture": scenario, "track": track, "assignment": index + 1, "block": block, "family": task_family,
                    "eligible_request_hour": round(eligible, 2), "submitted_hour": round(request, 2),
                    "first_customer_available_hour": early_availability, "published_hour": clock if new_release else None,
                    "named_resource": "specialist_planning_pool" if track == "rare" else None,
                    "allocation_hour": round(allocated, 2) if allocated is not None else None,
                    "released_hour": round(resource_release, 2) if resource_release is not None else None,
                    "completed_hour": round(completion, 2),
                    "baseline_test_block_reason": "entitlement" if new_release and index == 0 else "",
                }


def cohort_fixture():
    for home in range(1, 1081):
        first_day = 5 if home <= 14 else 1
        last_day = 84 if 14 < home <= 35 else 90
        days = (3, 2, 3) if 35 < home <= 55 else (3, 4, 3)
        yield {
            "home": home, "funding": "provider_benefit" if home % 3 == 0 else "paid",
            "first_entitled_day": first_day, "last_entitled_day": last_day,
            "eligible_nonconsecutive_days_block_1": days[0],
            "eligible_nonconsecutive_days_block_2": days[1],
            "eligible_nonconsecutive_days_block_3": days[2],
            "eligible_active_whole_window": first_day == 1 and last_day == 90 and min(days) >= 3,
        }


def score_fixture(trials):
    for fixture in sorted({row["fixture"] for row in trials}):
        rows = [row for row in trials if row["fixture"] == fixture]
        tracks = {track: [r for r in rows if r["track"] == track] for track in ("baseline", "premium", "rare")}
        def start(row):
            publication = row["published_hour"]
            return min(publication, row["first_customer_available_hour"]) if publication is not None else row["eligible_request_hour"]

        def timely(row):
            return row["completed_hour"] - start(row) <= 24

        family_pass = all(sum(timely(r) for r in tracks["baseline"] if r["family"] == family) >= 4
                          for family in ("fetch", "compatible_move", "linen_sort"))
        release_on_time = [sum(timely(r) for r in tracks["premium"] if r["block"] == block) for block in (1, 2)]
        premium_denial = any(r["baseline_test_block_reason"] == "entitlement" for r in tracks["premium"])
        queue = [sum(r["allocation_hour"] > r["eligible_request_hour"] for r in tracks["rare"] if r["block"] == n)
                 for n in (1, 2, 3)]
        accepted = {track: sum(timely(r) for r in assignments) for track, assignments in tracks.items()}
        yield {
            "fixture": fixture, "baseline_accepted": accepted["baseline"], "premium_accepted": accepted["premium"],
            "rare_accepted_within_24h": accepted["rare"], "baseline_families_pass": family_pass,
            "first_release_day_accepted": release_on_time[0], "second_release_day_accepted": release_on_time[1],
            "baseline_denied_by_entitlement": premium_denial,
            "block_1_positive_waits": queue[0], "block_2_positive_waits": queue[1], "block_3_positive_waits": queue[2],
            "illustrative_track_gates": min(accepted.values()) >= 26 and family_pass and min(release_on_time) >= 9
            and premium_denial and min(queue) >= 5,
        }


def upstream():
    with (ROOT / CONFIG["e133_path"]).open(newline="") as stream:
        return {int(r["calendar_year"]): int(r["us_active_households"])
                for r in csv.DictReader(stream) if r["prices"] == "reference"}


def category(name, offer, n, homes):
    if name.startswith("depicted_high"):
        return homes, round(homes * offer["depicted_attach"] * CONFIG["high_ramp"][n])
    anchor = "base" if name in ("base", "downside") else "central"
    channel = round(offer[anchor + "_channel"] * CONFIG["ramp"][n])
    stress = 0.62 if name == "downside" else 1
    return channel, round(channel * offer[anchor + "_attach"] * stress)


def finances(e133):
    for name, offer in CONFIG["offers"].items():
        for key, case in CONFIG["cases"].items():
            yield from operating(name, offer, key, case, e133)


def operating(name, offer, key, case, e133):
    us = foreign = old_national = old_working = 0
    npv = balance = -offer["initial_cash"] * case["cost"]
    peak = -balance
    for n in range(CONFIG["operating_years"]):
        year = CONFIG["first_year"] + n
        channel, national = category(key, offer, n, e133[year])
        retention = 1 - case["churn"]
        us_target = round(national * offer["seller_share"])
        foreign_target = round(us_target * offer["export_attach"]) if year >= 2033 else 0
        us_keep, foreign_keep = (round(current * retention) for current in (us, foreign))
        need_us, need_foreign = max(0, us_target - us_keep), max(0, foreign_target - foreign_keep)
        automation = year >= case["robotics"]
        standard = offer["pre_cap"]
        if automation:
            capacity = offer["auto_first_cap"] * offer["auto_growth"] ** (year - case["robotics"])
            standard = min(round(capacity), offer["auto_max_cap"])
        extra = max(0, need_us + need_foreign - standard) if case.get("extra_capacity") else 0
        joined_us = min(need_us, standard + extra)
        joined_foreign = min(need_foreign, standard + extra - joined_us)
        end_us, end_foreign = us_keep + joined_us, foreign_keep + joined_foreign
        billable, billable_foreign = (us + end_us) / 2, (foreign + end_foreign) / 2
        accounts = billable + billable_foreign
        domestic_price_eq = billable + billable_foreign * offer["export_price"]
        reqs = accounts * offer["requests_per_account_year"]
        physical_pass = offer["fraction_completed_after" if automation else "fraction_completed_before"]
        requests_equiv = domestic_price_eq * offer["requests_per_account_year"]
        resource = reqs * offer["shared_hours_per_request"]
        # Size lanes by annual reserved hours. Peak-city service needs a separate event simulation.
        capacity_lanes = ceil(resource / (8760 * 0.70))
        access_revenue = domestic_price_eq * (offer["base_fee"] + offer["premium_fee"] * offer["premium_share"]) * case["price"]
        job_revenue = requests_equiv * physical_pass * offer["job_price"] * case["price"]
        revenue = access_revenue + job_revenue
        per_request = offer["physical_support_after_per_request" if automation else "physical_support_before_per_request"]
        activation = offer["activation_cost_after" if automation else "activation_cost_before"]
        # Reserved resource hour rate covers effective utilization and contractor margin.
        part = resource * offer["resource_cost_per_hour"]
        variable = (accounts * offer["yearly_service_cost"] + reqs * per_request + part
                    + (joined_us + joined_foreign) * activation) * case["cost"]
        fixed = offer["fixed_opex"] * (1 + offer["fixed_growth"]) ** n * case["cost"]
        capex = (extra * offer["extra_capacity_cost"] + (joined_us + joined_foreign) * offer["per_new_capex"]) * case["cost"]
        working = revenue * CONFIG["working_capital_fraction"]
        cash = revenue - variable - fixed - capex - (working - old_working)
        balance += cash
        peak = max(peak, -balance)
        npv += cash / (1 + CONFIG["discount_rate"]) ** (n + 1)
        yield {
            "offer": name, "case": key, "year": year, "us_channel": channel, "us_national_active_target": national,
            "us_national_new_needed_including_churn": national - round(old_national * retention),
            "seller_us_target": us_target, "seller_us_end": end_us, "seller_export_end": end_foreign,
            "us_activations": joined_us, "export_activations": joined_foreign, "standard_activation_cap": standard,
            "added_activation_slots": extra, "unserved_us": need_us - joined_us, "unserved_export": need_foreign - joined_foreign,
            "assumed_physical_automation_gate": automation, "rare_requests": round(reqs), "rare_success_estimate": round(reqs * physical_pass),
            "shared_resource_hours": round(resource), "resource_lanes_at_70pct_load": capacity_lanes,
            "entitlement_revenue": round(access_revenue), "job_revenue": round(job_revenue), "revenue": round(revenue),
            "variable": round(variable), "incl_compute_resource": round(part * case["cost"]),
            "fixed": round(fixed), "growth_capex": round(capex), "working_cash": round(working),
            "cash": round(cash), "cash_to_date": round(balance), "npv": round(npv), "peak_deficit": round(peak),
        }
        us, foreign, old_national, old_working = end_us, end_foreign, national, working


def main():
    trace = list(waits())
    fixture = list(audit_example())
    for name, rows in (
        ("annual", finances(upstream())), ("queue_events", trace), ("queue_summary", wait_summary(trace)),
        ("synthetic_requests", fixture), ("synthetic_scores", score_fixture(fixture)),
        ("synthetic_cohort", cohort_fixture()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
