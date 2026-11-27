"""Compare managed population evidence, habitat capacity and funding needs."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import TAXA, Population, PrairieYear, shared_site

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP = (.10, .22, .38, .53, .65, .75, .87, .94, 1, 1.06)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in r.items()}
                for r in DictReader(stream)]


def qualification(cases):
    for case in cases:
        legacy = tuple(Population(f"legacy-{taxon}", taxon, True, False, 0,
                                  tuple(PrairieYear(y, int(case[f"legacy_{taxon}"]), True, 5) for y in (2035, 2036)),
                                  {}, False) for taxon in TAXA)
        new = tuple(Population("joint" if case["single_new_site"] else f"new-{taxon}", taxon, True, True, .937,
                               tuple(PrairieYear(y, int(case[f"new_{taxon}"]) - (2036 - y), True,
                                                 int(case["post_2031_additions"])) for y in range(2032, 2037)),
                               {y: int(case[f"{taxon}_recruits"]) for y in (2034, 2035)},
                               bool(case["net_replacement_verified"])) for taxon in TAXA)
        continuation = all(p.sustained() for p in legacy)
        habitat = {"joint": case["shared_eligible_acres"]}
        joint = continuation and shared_site(new, habitat, Population.additional)
        verified_alternative_grazing = case["alternative_grazing_acres"] >= 5000 and bool(case["matched_mosaic_verified"])
        yield dict(case=case["case"], established_continuity=continuation,
                   new_bison=new[0].additional(), new_attwater=new[1].additional(),
                   both_new_texas=continuation and all(p.additional() for p in new),
                   same_new_prairie=joint,
                   same_prairie_two_recruit_cohorts=joint and shared_site(new, habitat, Population.recruits),
                   five_year_same_prairie_replacement=joint and shared_site(new, habitat, Population.persists),
                   ordered_matched_grazing_new_bird=not joint and continuation and verified_alternative_grazing and new[1].additional(),
                   globally_extinct_identity_and_recruitment=False)


def fund(cases):
    for c, path in product(cases, ("planned", "staffed", "downside")):
        prior_initial = cumulative = npv = worst = 0
        for year, fraction in enumerate(RAMP, 2028):
            service = round(c["managed_acres_2036"] * fraction)
            capital_area = service * (285 if path == "downside" else 230)
            direct_acre = 74 if path == "downside" else 59
            if path == "planned" and c["case"] == "high" and year >= 2034:
                direct_acre -= 6
            operating = 550_000 + .02 * capital_area + direct_acre * service
            capital = max(0, capital_area - prior_initial)
            awards = (operating + capital) * c["major_funder_fraction"] * (.83 if path == "downside" else 1)
            program_gap = operating + capital - awards
            gap = program_gap - min(150_000, service * 6)
            cumulative += gap
            npv += gap / 1.12 ** (year - 2027)
            worst = max(worst, cumulative)
            prior_initial = capital_area
            yield dict(case=c["case"], path=path, year=year, funded_managed_acres=service,
                       direct_site_operating=round(operating), incremental_habitat_capital=round(capital),
                       eligible_funder_disbursement=round(awards), residual_gap=round(gap),
                       discounted_gap_to_date=round(npv), peak_gap=round(worst))


def capacity():
    for share, acres_per_bison, annual_rate, additions in product((.55, .75), (25, 60, 100), (.85, .9, 1), (0, 8, 20)):
        final = 60
        for _ in range(4):
            final = final * annual_rate + additions
        yield dict(usable_acres=round(5000 * share), acres_per_bison=acres_per_bison,
                   simple_bison_capacity=int(5000 * share / acres_per_bison), bird_annual_multiplier=annual_rate,
                   effective_annual_additions=additions, expected_fifth_season_birds=round(final, 2))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(qualification(cases)))
    write_rows(out / "prairie_funding.csv", list(fund(cases)))
    write_rows(out / "range_and_demography.csv", list(capacity()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
