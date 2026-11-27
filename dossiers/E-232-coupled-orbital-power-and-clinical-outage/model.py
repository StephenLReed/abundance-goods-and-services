"""Replay independently scored simultaneous loss and funded defensive continuity."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import Cohort, FleetHour, Incident

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP = (.035,.081,.153,.254,.39,.54,.72,.87,1,1.08)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def fixture(p):
    return Incident(bool(p["actual_event"]), int(p["utility_accounts"]), bool(p["orbital_externally_verified"]),
                    int(p["consented_customers_enrolled"]), p["orbital_use"],
                    tuple(FleetHour(i, 1000, int(p["all_fleet_losses"]) - 3 * i, int(p["orbital_path_losses"]), 9)
                          for i in range(4)),
                    Cohort(int(p["due_patients"]), int(p["actual_late"]), int(p["unknown_care"]), True),
                    True, False, p["protected_fleet_share"], Cohort(121, int(p["patch_late"]), 0, True),
                    bool(p["verified_patch"]))


def proof(cases):
    for p in cases:
        record = fixture(p)
        yield dict(case=p["case"], qualifying_actual_regional_exposure=record.common(),
                   joint_clinical_loss=record.qualifies(), material_utility_causal_variant=record.qualifies(utility=True),
                   approved_patch_specific=record.qualifies(patch=True), ordered_matched_continuity=record.preserved(),
                   patients_bound_lower_timely=round(1-(record.care.verified_late_or_missing_care+record.care.unknown)
                                                      / record.care.original_unique_people_due, 5),
                   us_preparedness_regions=int(p["preparedness_regions_active"]))


def resilience():
    for dependence, fallback in product((.12, .25, .35, .50), (.8, .85, .90, .96, .99)):
        pathway_unserved = dependence * (1-fallback)
        late = pathway_unserved + .015*(1-pathway_unserved)
        yield dict(shared_dependence=dependence, timely_equivalent_recovery=fallback,
                   synthetic_due=1000, original_misses=round(1000*late), timely=round(1-late, 5))
    # Same architecture should verify its own operator and clinical scope.


def budget(cases, delay=False, adverse=False):
    for p in cases:
        prior = terminal_cash = pv = 0
        for year, f in enumerate(RAMP, 2028):
            regions = round(p["preparedness_regions_active"] * f)
            protected = int(regions * p["essential_households_per_region"])
            robotic = p["case"] == "high" and year >= 2034 + 3 * delay
            standing = 354_000 * regions
            staffed = protected * (19 + 43 * p["clinical_staffed_share"] + (0 if robotic else 9))
            support = protected * (31 if robotic else 39)
            deployment = max(0, regions - round(.98*prior)) * (1_610_000 if robotic else 1_920_000)
            cost = (standing + staffed + support + deployment) * (1.16 if adverse else 1)
            funded_cash = (standing + .9*staffed + .92*support + deployment) * (.85 if adverse else 1)
            gap = cost - funded_cash
            terminal_cash += gap
            pv += gap / 1.04**(year-2027)
            prior = regions
            yield dict(case=p["case"], year=year, delayed_physical=delay, stressed_adverse=adverse,
                       regional_enrollments=regions, protected_household_equivalents=protected,
                       standby_obligations=round(standing), provider_cost=round(staffed),
                       scheduled_power_and_local_service=round(support), new_regional_integration=round(deployment),
                       annual_public_and_partner_cash=round(cost), support_contract_receipts=round(funded_cash),
                       signed_funding_gap=round(gap), cumulative_gap=round(terminal_cash), pv_gap=round(pv))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/"projections"
    cases = load("cases.csv")
    write_rows(out/"qualification.csv", list(proof(cases)))
    write_rows(out/"fallback_sizing.csv", list(resilience()))
    full = list(budget(cases)) + list(budget([cases[-1]], delay=True)) + list(budget([cases[-1]], delay=True, adverse=True))
    write_rows(out/"regional_program_cash.csv", full)
    replay_annual_service_offers(load("offers.csv"), cases, out)
