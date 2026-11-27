"""Replay like-for-like real phase costs, capital timing and commercial delivery."""

from csv import DictReader
from itertools import product
from math import log2
from pathlib import Path
import sys

from acceptance import Phase, Project, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

REFERENCE_UNIT_COST = 2_000_000
MIXES = {"reference_backloaded": (.10, .35, .55), "front_loaded_alternative": (.40, .30, .30)}
WEIGHTS = (.42, .33, .25)
DATES = (0, 2, 5)


def load(name):
    with (HERE / name).open(newline="") as handle:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(handle)]


def costs(p, year, locked):
    machinery = WEIGHTS[0] * (locked + (1 - locked) * (1 + p["machine_real_change"])**year)
    repeat = WEIGHTS[1] * (1 + p["repeatable_real_change"])**year
    site = WEIGHTS[2] * (1 + p["site_real_change"])**year
    return machinery + repeat + site, WEIGHTS[0] - machinery


def project(p, locked, mix, site_id):
    volume = 620 if site_id == "energy" else 560
    records = []
    for number, (year, fraction) in enumerate(zip(DATES, mix), 1):
        ratio, savings = costs(p, year, locked)
        delivered = volume * fraction
        installed_normalized = REFERENCE_UNIT_COST * ratio
        records.append(Phase(number, delivered, installed_normalized * delivered, installed_normalized,
                             REFERENCE_UNIT_COST * savings, True))
    return Project(site_id, True, site_id, tuple(records), True)


def phase_replay(cases):
    for p in cases:
        for mix_name, mix in MIXES.items():
            for site_id, lock in (("energy", p["equipment_prelock"]), ("compute", p["second_development_prelock"])):
                built = project(p, lock, mix, site_id)
                first = built.phases[0]
                for phase in built.phases:
                    yield dict(case=p["case"], layout=mix_name, project=site_id, phase=phase.sequence,
                               locked_machinery_share=lock,
                               service_share=mix[phase.sequence - 1], independently_verified_fixture=built.qualifies(),
                               real_unit_ratio=round(phase.normalized_installed_cost_per_service_real_2025 / REFERENCE_UNIT_COST, 6),
                               constant_2025_allocated_overnight_cost=round(phase.overnight_allocated_cost_real_2025),
                               spending_vs_initial=round(phase.overnight_allocated_cost_real_2025 / first.overnight_allocated_cost_real_2025, 6),
                               machine_fixed_quantity_savings_pct_initial=round(phase.machine_price_saving_at_initial_quantities_per_service_real_2025
                                                                               / REFERENCE_UNIT_COST * 100, 3))


def adoption(cases):
    for p in cases:
        two = tuple(project(p, lock, MIXES["reference_backloaded"], site)
                    for site, lock in (("energy", p["equipment_prelock"]), ("compute", p["second_development_prelock"])))
        yield dict(case=p["case"], closed_matched_project_fixtures=qualifies(two),
                   us_feasible_candidate_developments=int(p["us_candidate_projects"]),
                   conditional_audited_qualifying_developments=int(p["us_verified_projects"]))


def supply(cases):
    for p in cases:
        for lock, financing, years in product((0, .35, .70), (.05, .09, .13), (2, 5)):
            ratio, attribution = costs(p, 5, lock)
            yield dict(case=p["case"], equipment_locked_fraction=lock, real_cost_of_funds=financing, build_years=years,
                       phase_three_real_overnight_unit_ratio=round(ratio, 5),
                       financed_unit_ratio_vs_original_overnight=round(ratio * (1 + financing)**(years / 2), 5),
                       real_price_savings_due_to_machine_share=round(attribution, 5))


def wright():
    for learning, stock_multiple, lock in product((.021, .2315), (1.5, 2, 4, 8), (0, .35, .70)):
        savings = WEIGHTS[0] * (1 - lock) * (1 - (1 - learning)**log2(stock_multiple))
        yield dict(conditional_machinery_learning_rate=learning, supervised_stock_multiple=stock_multiple,
                   already_price_locked_fraction=lock, matched_installed_unit_machinery_saving_points=round(savings * 100, 4))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    for name, rows in (("projects", phase_replay(cases)), ("adoption", adoption(cases)),
                       ("price_locks_and_financing", supply(cases)), ("experience_sensitivity", wright())):
        write_rows(out / f"{name}.csv", list(rows))
    replay_annual_service_offers(load("offers.csv"), cases, out)
