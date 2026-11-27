"""Replay motor learning, simulation escalation, recruitment sizing and site economics."""

from csv import DictReader
from math import ceil, log
from pathlib import Path
from statistics import NormalDist
import sys

from acceptance import DOMAINS, DomainTrial, SafetyCohort, Site, confirmed, confirmed_simulation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def fixture(p):
    sites = tuple(Site(domain, owner, 200, int(p["cues_each_site"]), True, p["safety_upper"],
                       .18, .17, 200, int(p["projected_understood"]))
                  for domain in sorted(DOMAINS) for owner in ("east", "west"))
    trials = (DomainTrial("basketball", "v1", True, True, p["basketball_retention"], .09, .29, .06,
                          frozenset(("east", "west")), 2, 128, 100, int(p["repeat_visits"]), 2),
              DomainTrial("inert_assembly", "v1", True, True, p["assembly_retention"], .04,
                          p["assembly_transfer"], .025, frozenset(("east", "west")), 2, 125, 100,
                          int(p["repeat_visits"]), 2))
    return sites, trials


def proof(cases):
    for p in cases:
        sites, trials = fixture(p)
        primary = confirmed(sites, trials)
        classes = {"missing_check", "incompatible_placement", "lost_view"}
        cohorts = tuple(SafetyCohort(site, key, int(p["stop_class_observations"]), 0,
                                     int(p["benign_observations"]), 0, True)
                        for site in ("east", "west") for key in sorted(classes))
        simulated = confirmed_simulation(cohorts, classes, p["case"] == "high")
        yield dict(case=p["case"], both_domains_confirmed=primary,
                   with_projected_room=confirmed(sites, trials, projected=True),
                   with_repeat_paid=confirmed(sites, trials, paid=True),
                   supervised_simulation=primary and simulated,
                   served_sports_sites=int(p["verified_candidate_sports_sites"]),
                   served_inert_assembly_sites=int(p["verified_candidate_training_sites"]),
                   paid_projected_site_contracts=int(p["projected_contracts"]))


def sizing():
    for comparisons in (2, 4):
        z_test = NormalDist().inv_cdf(1 - .05 / (2 * comparisons))
        z_power = NormalDist().inv_cdf(.8)
        for effect in (.3, .4, .5):
            raw = 2 * (z_test + z_power) ** 2 / effect**2
            for icc in (0, .04, .08):
                design = 1 + 11 * icc
                enrolled = ceil(raw * design / .85)
                yield dict(contrasts=comparisons, effect_sd=effect, icc=icc, design_effect=design,
                           learners_per_arm_task_enrolled=enrolled, whole_class_enrolment_per_arm=12 * ceil(enrolled / 12),
                           independent_zero_misses_for_1pct_upper=ceil(log(.05) / log(.99)))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "trial_sizing.csv", list(sizing()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
