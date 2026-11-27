"""Replay projected lawful reserve, causally distinct outcomes and service businesses."""

from csv import DictReader
from datetime import date
from itertools import product
from math import comb
from pathlib import Path
import sys

from acceptance import Event, Hour, consequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as handle:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(handle)]


def replay(cases):
    for p in cases:
        remaining = 1 - p["prior_affected_share"] + min(p["prior_affected_share"], p["lawful_station_reserve"],
                                                        p["independent_connector_reserve"], p["accepted_processing_capacity"])
        retained = round(remaining * 100, 6)
        event = Event(True, date(2036, 7, 3), 11000 if p["exact_external_fleet_evidence"] else 123, 3, True, True,
                      bool(p["sovereign_transfer"]), bool(p["authority_actually_exercised"]), int(p["days_de_facto"]),
                      bool(p["license_restriction"]), bool(p["exact_external_fleet_evidence"]))
        weights = {"consumer": 70, "institutional": 30}
        data = [Hour(i, k, cap, (round(cap * retained / 100, 6) if i < 36 else cap))
                for i in range(168) for k, cap in weights.items()]
        impact = consequence(data, set(weights), True)
        formal = event.formal()
        yield dict(case=p["case"], real_formal_transfer_fixture=formal, real_30_day_takeover_fixture=event.de_facto(),
                   real_formal_with_external_exact_fleet=formal and event.externally_verified_exact_fleet,
                   outside_host_service_retained_worst_day_pct=retained, formal_material_loss=formal and impact == "loss",
                   formal_preserved=formal and impact == "preserved",
                   ordered_regulatory_service_event=not formal and event.eligible() and event.licensing_restriction_independent,
                   ordered_regulatory_with_material_loss=not formal and event.eligible()
                   and event.licensing_restriction_independent and impact == "loss",
                   exercised_reserve_proof=retained > 90, us_candidate_corporate_networks=int(p["commercial_candidate_networks"]),
                   distinct_lawful_reserve_programs=int(p["lawful_reserve_programs"]))


def reliability():
    for sites, marginal, common in product((4, 6), (.03, .06), (0, .01, .02)):
        individual = (marginal - common) / (1-common)
        independent = sum(comb(sites,k) * individual**k * (1-individual)**(sites-k) for k in range(2,sites+1))
        yield dict(illustrative_sites=sites, marginal_loss=marginal, whole_system_common_floor=common,
                   at_least_two_lost=round(common + (1-common) * independent, 7))


def reserve_economics():
    for share, spare, policy in product((.15,.30,.45), (.12,.23,.35), (0,.5,1)):
        actually_legal = .90 * spare * policy
        available = 1 - share + min(actually_legal, share)
        fixed = 28_000_000 * spare
        residual_cost = 2_000_000 * (1 - available) * 24
        yield dict(original_country_share=share, reserved_spare_share=spare, compatible_lawful_fraction=policy,
                   first_day_retained=round(available, 5), annual_reserve_contract_cash=round(fixed),
                   illustrative_24_hour_uncovered_service_value=round(residual_cost))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(replay(cases)))
    write_rows(out / "dependence.csv", list(reliability()))
    write_rows(out / "reserve_and_exposure.csv", list(reserve_economics()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
