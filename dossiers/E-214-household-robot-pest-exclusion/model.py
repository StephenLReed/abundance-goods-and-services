"""Replay whole-case evidence, detection precision and category economics."""

from itertools import product
from pathlib import Path
import sys

from acceptance import TAXA, YEARS, HouseholdYear, Task, all_tasks, repeat_homes

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import load


def proof(cases):
    for c in cases:
        tasks = tuple(Task(taxon, int(c["episodes_per_taxon"]), c["bounded_detection"], c["bounded_precision"],
                           c["cap_false_alerts"], c["availability"], c["robot_exclusion"], c["incursion_fall"],
                           c["robot_physical_success"], c["humane_completion"], c["harm_upper"],
                           c["recurrence_upper"], True) for taxon in sorted(TAXA))
        scope = dict(independent_homes=int(c["homes_in_trials"]), metros=int(c["metros"]))
        full = all_tasks(tasks, Task.nonlethal, **scope)
        household_rows = tuple(HouseholdYear(y, f"home-{i}", f"metro-{i % int(c['metros'])}", 7, 3, True,
                                             i < c["no_handoff_homes"])
                               for y, i in product(YEARS, range(int(c["both_years_qualified_homes"]))))
        retained, markets = repeat_homes(household_rows)
        retained_no_handoff, markets_no_handoff = repeat_homes(household_rows, no_handoff=True)
        paid = full and retained >= 10000 and markets >= 3
        category_eligible = c["eligible_pest_household_share"] * c["domestic_robot_households"]
        yield dict(case=c["case"], all_taxa_detected=all_tasks(tasks, Task.detection, **scope),
                   exclusion=all_tasks(tasks, Task.exclusion, **scope), physical=all_tasks(tasks, Task.removal, **scope),
                   full_humane_option=full, paid_retained_full_10k=paid,
                   qualified_paying_retainers=retained if full else 0,
                   no_handoff_full_10k=paid and retained_no_handoff >= 10000 and markets_no_handoff >= 3,
                   typical_use=paid and c["typical_qualifying_lower"] > .50,
                   ordered_protected_provider=not paid and c["protected_audited_both_years"] >= 10000
                   and bool(c["protected_evidence_scope_verified"]),
                   modeled_category_eligible=round(category_eligible),
                   modeled_category_typical_use_lower_households=round(category_eligible * c["typical_qualifying_lower"]),
                   illustrative_nonlethal_choosers_if_lower_use=round(category_eligible * c["typical_qualifying_lower"]
                                                                  * c["nonlethal_selection_share"]))


def burden():
    for band, false, human_minutes, resolution in product((.0005, .002, .005), (.00025, .001), (20, 90, 360), (.84, .94, .99)):
        true_signal = .95 * band
        misleading_signal = false * (1 - band)
        yield dict(home_hour_event_rate=band, false_positive_per_empty_hour=false,
                   precision=round(true_signal / (true_signal + misleading_signal), 4),
                   false_alerts_per_30_days=round(720 * misleading_signal, 4),
                   human_minutes_per_home_year=human_minutes,
                   home_year_cash_equivalent=round(216 + 45 * human_minutes / 60),
                   four_stage_joint_service_success=round(resolution ** 4, 5),
                   zero_harms_299_independent_one_sided_upper=round(1 - .05 ** (1 / 299), 5))


if __name__=="__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "household_cost_and_alerts.csv", list(burden()))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
