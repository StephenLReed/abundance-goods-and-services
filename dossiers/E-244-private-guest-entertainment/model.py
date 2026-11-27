"""Replay dual-offering evidence, trial sizing and commercial delivery."""

from csv import DictReader
from math import ceil, sqrt
from pathlib import Path
from statistics import NormalDist
import sys

from acceptance import PrivacyAudit, Session, Trial, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

OFFERINGS = {"A", "B"}
ACTIVITIES = {"video", "game"}


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def fixture(p, approach):
    sessions = tuple(Session(f"{offering}-{activity}-{i}", f"audit-{i % 29}", offering,
                             f"{offering}-home-{i % 12}", activity, True, True, 3.5 if i < 27 else None,
                             i < 30)
                     for offering in sorted(OFFERINGS) for activity in sorted(ACTIVITIES) for i in range(34))
    valid = bool(p[f"{approach}_privacy"])
    audit = tuple(PrivacyAudit(offering, True, True, True, True, True, valid, bool(p["included_for_both"]))
                  for offering in sorted(OFFERINGS))
    diff = p["native_reported_participation_lift"] if approach == "native" else p["neutral_lift"]
    trial = Trial(1420, True, True, diff, p[f"{approach}_cluster_lower"])
    return sessions, audit, trial


def results(cases):
    for p in cases:
        sessions, audit, trial = fixture(p, "native")
        neutral, neutral_audit, neutral_trial = fixture(p, "neutral")
        native_pass = qualifies(sessions, OFFERINGS, ACTIVITIES, audit, trial)
        appearance = Trial(1420, True, True, p["appearance_lift"], p["appearance_lower"])
        yield dict(case=p["case"], documented_native_participation=native_pass,
                   ordered_separate_controller=not native_pass and qualifies(neutral, OFFERINGS, ACTIVITIES, neutral_audit, neutral_trial),
                   native_with_included_normal_visit=qualifies(sessions, OFFERINGS, ACTIVITIES, audit, trial, included=True),
                   native_with_appearance_only_effect=native_pass and appearance.qualifies(),
                   native_deployed_monthly_households=int(p["native_monthly_households"]),
                   separate_deployed_monthly_households=int(p["neutral_monthly_households"]),
                   annualized_native_guest_opportunities=round(12 * p["native_monthly_households"] *
                                                               p["monthly_guest_opportunities_per_native_home"]))


def study_size():
    normal = NormalDist()
    for effect in (.08, .10, .12, .15):
        before = .5
        after = before + effect
        pooled = (before + after) / 2
        z = normal.inv_cdf(.975)
        raw = (z * sqrt(2 * pooled * (1 - pooled))
               + normal.inv_cdf(.8) * sqrt(before * (1 - before) + after * (1 - after))) ** 2 / effect ** 2
        for icc in (0, .15, .25):
            design = 1 + 4 * icc
            yield dict(true_lift=effect, cluster_size=5, icc=icc, design_effect=design,
                       complete_controls_per_arm=ceil(raw * design),
                       enrolled_per_arm_at_10pct_attrition=ceil(raw * design / .9),
                       approximate_pass_point_gate_at_sized_effect=round(normal.cdf(
                           (effect - .10) / sqrt((before * (1 - before) + after * (1 - after)) / raw)), 4))


def exposure():
    for independent in (20, 100, 300, 1000):
        yield dict(zero_events_effective_n=independent, upper_95_exposure_rate=round(1 - .05 ** (1 / independent), 6))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification_and_reach.csv", list(results(cases)))
    write_rows(out / "study_sizing.csv", list(study_size()))
    write_rows(out / "zero_exposure_bound.csv", list(exposure()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
