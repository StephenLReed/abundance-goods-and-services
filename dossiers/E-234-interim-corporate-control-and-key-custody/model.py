"""Replay delegation, joint approvals and audited governance business."""

from csv import DictReader
from datetime import date, datetime, timedelta
from itertools import product
from math import comb
from pathlib import Path
import sys

from acceptance import Case

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def fixture(p, standing=True):
    trigger = datetime(2036, 5, 23, 11)
    route = "standing" if standing else "board"
    start = trigger + timedelta(hours=p[f"{route}_hours"])
    return Case(210_000_000, True, 3, 120, date(int(p["rule_year"]), 10, 1) if standing else trigger.date(),
                trigger, start, start + timedelta(days=7), standing, bool(p["unexpected_trigger"]),
                ("vendor", "operations")[:int(p[f"{route}_classes"])], False,
                bool(p["custody_maintained"]), False, bool(p["scenario_public_observation"]))


def proof(cases):
    for p in cases:
        standing, board = fixture(p), fixture(p, False)
        primary = standing.qualifies()
        yield dict(case=p["case"], exact_2031_exercised=primary,
                   adopted_2029_to_2033_exercised=standing.qualifies(wider=True),
                   public_exact_2031_exercised=standing.qualifies(public=True),
                   official_ordered_board_case=not primary and board.qualifies(standing=False),
                   realistic_us_eligible_candidates=int(p["eligible_design_partners"]),
                   adopted_governance_instrument=int(p["ordinary_adoption_count"]),
                   exact_2031_standing_instruments=int(p["exact_2031_adopters"]))


def readiness():
    for holders, required, chance, correlated_loss in product((3, 5), (2, 3), (.65, .85), (0, .08, .20)):
        available = (1 - correlated_loss) * sum(comb(holders, n) * chance**n * (1 - chance)**(holders - n)
                                                  for n in range(required, holders + 1))
        yield dict(nominated_custodians=holders, needed_approvals=required, independently_available=chance,
                   whole_group_unavailable_shock=correlated_loss, reserved_decision_quorum=round(available, 6))


def rare_trigger():
    for annual, firms, duration in product((.003, .008, .02), (10, 40, 210), (2, 4.75)):
        one = 1 - (1 - annual)**duration
        yield dict(synthetic_annual_eligible_trigger=annual, firms=firms, exposed_years=duration,
                   one_firm_trigger=round(one, 6), any_trigger_if_independent=round(1-(1-one)**firms, 6))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "reserved_approval_capacity.csv", list(readiness()))
    write_rows(out / "trigger_sensitivity.csv", list(rare_trigger()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
