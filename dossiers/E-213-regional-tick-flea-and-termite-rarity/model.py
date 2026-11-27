"""Join tick, flea and occupied-building outcomes on identical original area and years."""

from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows
from pest_contract import ACTIVITY_YEARS, PROPERTY_YEARS, District, RarityYear, load, public_cash, same_area_years


def proof(cases):
    animal = {c["case"]: c for c in load(HERE.parent / "E-266-regional-tick-and-flea-exposure", "cases.csv")}
    buildings = {c["case"]: c for c in load(HERE.parent / "E-267-regional-termite-building-infestation", "cases.csv")}
    for c in cases:
        case = c["case"]
        area = District("TX-candidate", 2830, int(c["regional_population"]), True)
        a, b = animal[case], buildings[case]
        matching_population = area.residents == a["regional_population"] == b["regional_population"]
        scope = area.key if matching_population else "unmatched"
        scopes = (("human_tick", a["human_tick_upper"], a["tick_reduction_lower"], .005, 1.02),
                  ("pet_tick", a["pet_tick_upper"], a["tick_reduction_lower"], .005, 1.02),
                  ("flea_peak", a["flea_home_upper"], a["flea_reduction_lower"], .01, 1.02),
                  ("flea_shoulder", .98 * a["flea_home_upper"], a["flea_reduction_lower"], .01, 1.02),
                  ("termite", b["pooled_upper"], b["pooled_reduction_lower"], .01, 1.11))
        recent = {}
        long = []
        for taxon, upper, reduction, ceiling, growth in scopes:
            rows = tuple(RarityYear(y, taxon, scope, upper * (growth if y == 2034 else 1), reduction, True)
                         for y in ACTIVITY_YEARS)
            recent[taxon] = same_area_years(area, rows[1:], PROPERTY_YEARS, lambda r: r.qualifies(ceiling))
            long.append(same_area_years(area, rows, ACTIVITY_YEARS, lambda r: r.qualifies(ceiling)))
        full = all(recent.values())
        wildcard = all(c[f"wild_{taxon}_reduction_lower"] >= .90 for taxon in ("tick","flea","termite"))
        protected = (not full and c["min_protected_access_share"] >= .80 and c["min_protected_use_share"] >= .50
                     and bool(c["confirmed_protected_endpoints"]))
        yield dict(case=case, tick_human_and_pet=recent["human_tick"] and recent["pet_tick"],
                   both_flea_windows=recent["flea_peak"] and recent["flea_shoulder"], termites=recent["termite"],
                   joint_same_area_both_years=full, joint_three_years=all(long),
                   joint_wild_90=full and wildcard, ordered_protected_services=protected)


def missed_frames():
    for bound, unanswered, attributable in product((.004, .0075, .009), (.001, .003, .008), (.55, .75, .92)):
        corrected = bound * (1 - unanswered) + unanswered
        yield dict(covered_frame_prevalence=bound, original_frame_unresolved_share=unanswered,
                   original_adverse_sample_prevalence=round(corrected, 6), qualified_relative_lower=attributable,
                   one_percent_and_half_reduction=corrected <= .01 and attributable >= .5)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load(HERE, "cases.csv")
    write_rows(out / "qualification.csv", list(proof(cases)))
    write_rows(out / "original_frame_sensitivity.csv", list(missed_frames()))
    write_rows(out / "district_funding.csv", list(public_cash(cases)))
    replay_annual_service_offers(load(HERE, "offers.csv"), cases, out)
