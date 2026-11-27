"""Replay matched mission gates and incremental program cash."""

from csv import DictReader
from dataclasses import replace
from datetime import date
from math import log10
from pathlib import Path
import runpy
import sys

from acceptance import AcousticReport, AircraftProgram, PassengerLeg, meets_exterior

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

ENERGY = runpy.run_path(str(next(HERE.parent.glob("E-111*/mission.py"))))
RAMP = (.015, .043, .085, .153, .239, .368, .545, .746, 1, 1.17)
RECEPTORS = ("residential", "sensitive", "community")


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def fixture(p, conventional=False):
    legs = []
    for i in range(int(p["legs"])):
        distance = 1500 if i < p["loaded_1500"] else 1000 if i < p["loaded_1000"] else 500 if i < p["loaded_500"] else 350
        legs.append(PassengerLeg(f"id-{i}", f"tail-{i % 2}", "A", "B" if i % 3 else "C",
                                 date(2036, 1, 1), True, True, distance, 6, 600, True, bool(p["crewless"])))
    readings = {f"tail-{i}": (p["cabin_dba"] - .6, p["cabin_dba"] - .15, p["cabin_dba"]) for i in range(2)}
    program = AircraftProgram(10, 51000, True, (0., 0., 0.) if conventional else (.99, .99, .98),
                              True, tuple(legs), True, readings, bool(p["crewless"]))
    reports = tuple(AcousticReport(airport, phase, receptor,
                    frozenset(f"{airport}-{phase}-{j}" for j in range(max(16, int(p["absolute_independent_observations"])))),
                    frozenset(("tail-0", "tail-1")), p["exterior_LAmax"],
                    max(p["exterior_SEL"], 5.02) if conventional and p["case"] == "central" else p["exterior_SEL"],
                    True, True, True, int(p["absolute_independent_observations"]), 0,
                    p["absolute_cap_dba"], True)
                    for airport in ("A", "B") for phase in ("takeoff", "arrival") for receptor in RECEPTORS)
    return program, reports


def qualification(cases):
    for case in cases:
        program, reports = fixture(case)
        conventional, comparator = fixture(case, conventional=True)
        tails = {r: program.qualifying_tails(r) for r in (500, 1000, 1500)}
        primary = {f"combined_{r}": meets_exterior(reports, RECEPTORS, available) for r, available in tails.items()}
        yield dict(case=case["case"], cabin_loaded_500=bool(tails[500]), **primary,
                   absolute_cap=meets_exterior(reports, RECEPTORS, tails[500], absolute=True),
                   cockpit_free=meets_exterior(reports, RECEPTORS, program.qualifying_tails(500, crewless=True)),
                   ordered_conventional=not primary["combined_500"] and meets_exterior(
                       comparator, RECEPTORS, conventional.qualifying_tails(500, electric=False)))


def energy():
    for label in ("REFERENCE", "FAVORABLE"):
        original = ENERGY[label]
        treated = replace(original, fixed_empty_fraction=original.fixed_empty_fraction + 500 / original.gross_kg,
                          propulsive_efficiency=original.propulsive_efficiency - .03,
                          climb_efficiency=original.climb_efficiency - .03)
        for design, airframe in (("baseline", original), ("acoustic_integration", treated)):
            for distance in (500, 1000, 1500):
                for wind in (0, 50):
                    _, required = airframe.mission(distance, wind)
                    threshold = required * 1000 / (airframe.allocation_kg * airframe.usable_charge * airframe.end_of_life_fraction)
                    yield dict(profile=label.lower(), treatment=design, destination_nmi=distance, outbound_headwind_kt=wind,
                               allocation_kg=round(airframe.allocation_kg), pack_threshold_wh_kg=round(threshold),
                               spread_to_e111_upper_639_wh_kg=round(threshold - 639))


def sound():
    for share in (.30, .50, .70, (1 - 10**(-.5)) / .9, .80):
        drop = -10 * log10(1 - share + share * .1)
        for frequency in (1, 2, 3, 4):
            yield dict(treated_source_share=round(share, 5), component_drop_db=10, whole_drop_db=round(drop, 3),
                       relative_pass_frequency=frequency, relative_aircraft_source_energy=round(frequency * 10**(-drop / 10), 4))


def adoption(cases):
    for p in cases:
        for year, ramp in enumerate(RAMP, 2028):
            electric = round(p["electric_500_active"] * ramp) if year >= 2035 else 0
            yield dict(case=p["case"], year=year,
                       electric_500_active=electric,
                       electric_1000_subset=round(p["electric_1000_active"] * ramp) if year >= 2035 else 0,
                       electric_1500_subset=round(p["electric_1500_active"] * ramp) if year >= 2036 else 0,
                       cockpitfree_subset=round(p["cockpitfree_active"] * ramp) if year >= 2036 else 0,
                       fallback_or_parallel_conventional_active=round(p["quiet_conventional_active"] * ramp),
                       conventional_adjacent_universe=round(p["market_qualified_candidate_tails"] * ramp))


def finance(cases, offers, delayed=False):
    for p in cases:
        target = {"series_aircraft": p["electric_500_active"],
                  "conventional_quiet_retrofit": p["market_qualified_candidate_tails"],
                  "fleet_noise_measurement_contract": p["market_qualified_candidate_tails"] * 1.65}
        for offer in offers:
            kind = offer["offer"]
            cumulative = npv = -offer["initial_capex"]
            peak = -cumulative
            last = previous_wc = 0
            for year, scale in enumerate(RAMP, 2028):
                active = round(target[kind] * offer["market_share"] * scale)
                if kind == "series_aircraft" and year < 2035:
                    active = 0
                annual = active if kind.endswith("_contract") else max(0, active - round(.96 * last))
                export = round(annual * offer["export_ratio"]) if year >= 2033 else 0
                revenue = (annual + export * offer["export_multiplier"]) * offer["price"]
                assembly = offer["assembly"]
                if p["case"] == "high" and year >= 2034 + 3 * delayed:
                    assembly *= 1 - offer["robot_assembly_reduction"]
                variable = (annual + export) * (offer["bom"] + assembly + offer["delivery"] + offer["support"])
                fixed = offer["fixed_opex"] * 1.02**(year - 2028)
                capex = .035 * revenue
                wc = .10 * revenue
                flow = revenue - variable - fixed - capex - (wc - previous_wc)
                cumulative += flow
                npv += flow / 1.12**(year - 2027)
                peak = max(peak, -cumulative)
                last, previous_wc = active, wc
                yield dict(case=p["case"], offer=kind, year=year, delayed_robotics=delayed, annual_us_units=annual,
                           annual_export_units=export, revenue=round(revenue), variable_cost=round(variable),
                           fixed_opex=round(fixed), ongoing_capex=round(capex), working_capital=round(wc),
                           cash_flow=round(flow), cumulative_cash=round(cumulative), npv=round(npv), peak_deficit=round(peak))


def tam(offers):
    for offer in offers:
        yield dict(offer=offer["offer"], eligible_annual_us=round(offer["us_tam"]),
                   eligible_annual_world=round(offer["us_tam"] + offer["export_tam"]),
                   us_tam=round(offer["us_tam"] * offer["price"]),
                   world_tam=round((offer["us_tam"] + offer["export_tam"] * offer["export_multiplier"]) * offer["price"]))


def main(out):
    cases, offers = load("cases.csv"), load("offers.csv")
    for name, rows in (("qualification", qualification(cases)), ("adoption", adoption(cases)),
                       ("energy", energy()), ("acoustic", sound()), ("tam", tam(offers)),
                       ("annual", finance(cases, offers)), ("delay", finance(cases, offers, delayed=True))):
        write_rows(out / f"{name}.csv", list(rows))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections")
