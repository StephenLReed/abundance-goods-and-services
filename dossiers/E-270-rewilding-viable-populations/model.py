"""Replay proof, sustained detection and regional program funding under three demand cases."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import PERSISTENCE_YEARS, Landscape, SeasonalCount, Taxon, same_region_count

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

GROWTH = (.10, .22, .34, .48, .64, .77, .87, .94, 1, 1.07)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def sample(taxon, region, count, recruits, additions, net):
    seasons = tuple(SeasonalCount(year, max(0, int(count - (2036 - year) / 2)), True, int(additions))
                    for year in PERSISTENCE_YEARS)
    return Taxon(taxon, region, True, True, .94, True, 20, seasons, 3 if count >= 20 else 2, 3,
                 {"cohort-a": int(recruits), "cohort-b": int(recruits)}, .91, .87, net, True)


def proof(cases):
    for c in cases:
        region = Landscape("regional", c["total_managed_acres_2036"] / c["programs"], True, True)
        taxa = tuple(sample(f"native-{branch}", region.original_id, c[f"mature_{branch}"],
                            c[f"recruits_{branch}"], c["additional_after2031"], c["net_local_replacement_lower"])
                     for branch in ("first", "second"))
        core = same_region_count(taxa, region, Taxon.viable)
        long = same_region_count(taxa, region, Taxon.self_replacing)
        islands = {site: Landscape(site, 0, True, True, site) for site in ("Palmyra", "Guam")}
        sihek = {site: sample("sihek", site, c[f"{site.lower()}_adults"], c[f"{site.lower()}_recruits"], 4, -1)
                 for site in islands}
        resident_reference = tuple(sample(f"resident-{i}", region.original_id, 36, 6, 0, 3) for i in (1, 2))
        validated_resident_reference = same_region_count(resident_reference, region, Taxon.resident_fitness) == 2
        historical_two_functions = (min(c["alternative_function_a"], c["alternative_function_b"]) >= .20
                                    and validated_resident_reference)
        yield dict(case=c["case"], single_eligible_region_native_taxa=core, two_native_taxa=core >= 2,
                   two_five_year_self_replacing=long >= 2, palmyra_sihek=sihek["Palmyra"].viable(islands["Palmyra"]),
                   native_guam_sihek=sihek["Guam"].viable(islands["Guam"]),
                   ordered_matched_function_habitat=core < 2 and historical_two_functions and region.established(),
                   global_extinct_identity_observed=False)


def funding(cases):
    for c, timing in product(cases, ("planned", "staffed", "downside")):
        prior_capital = cumulative = discounted = 0
        for year, fraction in enumerate(GROWTH, 2028):
            acres = round(c["total_managed_acres_2036"] * fraction)
            capex = acres * (390 if timing == "downside" else 325)
            operation = 650_000 + c["programs"] * 175_000 + acres * (66 if timing != "downside" else 82)
            if c["case"] == "high" and timing == "planned" and year >= 2034:
                operation -= acres * 5.8
            investment = capex - prior_capital
            requirement = operation + investment
            award_factor = c["authorized_awards_fraction"] * (.85 if timing == "downside" else 1)
            remainder = requirement * (1 - award_factor)
            cumulative += remainder
            discounted += remainder / 1.12 ** (year - 2027)
            prior_capital = capex
            yield dict(case=c["case"], timing=timing, year=year, active_managed_acres=acres,
                       field_operations=round(operation), habitat_capital_spend=round(investment),
                       committed_disbursement=round(requirement * award_factor), funding_gap=round(remainder),
                       cumulative_gap=round(cumulative), discounted_gap_to_date=round(discounted))


def uncertainty():
    for visits, independent_detection, net_population, additions in product((2, 3, 5), (.35, .5, .75), (.82, .92, 1.02), (0, 6, 12)):
        population = 50
        for _ in range(4):
            population = net_population * population + additions
        yield dict(independent_survey_count=visits, sensitivity_per_round=independent_detection,
                   chance_of_missing_eligible_present_cohort=round((1 - independent_detection) ** visits, 5),
                   annual_net_population_multiplier=net_population, deliberate_annual_additions=additions,
                   modeled_fifth_season_population=round(population, 2))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "demographic_sensitivity.csv", list(uncertainty()))
    write_rows(out / "regional_funding.csv", list(funding(cases)))
    replay_annual_service_offers(load("offers.csv"), cases, out)
