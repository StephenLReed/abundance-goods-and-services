"""Calculate peak reference optics and replay conditional garden service cases."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import YEARS, GardenVisitPanel, PathYear, observed, paid_sites

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

REFERENCE_LUMENS = 3.4e-8


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{key: value if key in {"case", "offer", "target_column"} else float(value)
                 for key, value in row.items()} for row in DictReader(stream)]


def qualification(cases):
    for case in cases:
        properties = range(int(case["verified_gardens"]))
        observations = tuple(GardenVisitPanel(str(i), 5, .88, .82, True) for i in properties)
        gain = case["marker_improvement"]
        major = case["case"] == "high"
        paths = tuple(PathYear(str(i), f"independent-op-{i}", year, 2, .91 if gain >= .15 else .76,
                               gain, gain - .08, case["plant_mean_lux"], case["plant_min_lux"],
                               case["plant_vertical_lux"], .003, .94 if major else .62,
                               -.038 if major else -.23, 480, True, True, True, 10,
                               case["plant_reliability"], .984, 1.51, .31, .21,
                               case["tree_share"], 3 if major else 0)
                      for i, year in product(properties, sorted(YEARS)))
        standalone_paid = paid_sites(paths)
        yield dict(case=case["case"], three_visible_gardens=observed(observations),
                   markers=any(path.marker() for path in paths), supplemental=any(path.supplemental() for path in paths),
                   fixture_off_demonstration=any(path.standalone() for path in paths), repeat_paid=standalone_paid,
                   material_tree_service=paid_sites(paths, tree=True),
                   ordered_powered_alternative=not standalone_paid and paid_sites(paths, powered=True))


def optics():
    for area, flowers, capture, gain in product((20, 35), (1000, 2000, 5000), (.15, .25, .75), (1, 10000, 1000000)):
        peak = flowers * gain * REFERENCE_LUMENS
        mean = peak * capture / area
        yield dict(path_area_m2=area, flower_reference_units=flowers, intercepted_fraction=capture,
                   optical_gain_per_reference=gain, predicted_peak_mean_lux=round(mean, 10),
                   gain_needed_for_point_zero_one_lux=round(.01 * area / (capture * flowers * REFERENCE_LUMENS)),
                   gain_needed_for_one_lux=round(area / (capture * flowers * REFERENCE_LUMENS)))


def powered():
    for number, plant_blocked_fraction, energy_price in product((6, 8, 12), (.10, .30, .60), (.12, .16, .26)):
        optical_mean = number * 20 * .25 * (1 - plant_blocked_fraction) / 20
        kwh = number * .003 * 4 * 365
        yield dict(shielded_fixtures=number, plant_blocked_share=plant_blocked_fraction,
                   predicted_mean_lux=round(optical_mean, 2), installed_power_w=number * 3,
                   energy_kwh=round(kwh, 2), annual_electric_cost=round(kwh * energy_price, 2))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(qualification(cases)))
    write_rows(out / "target_optical_footprint.csv", list(optics()))
    write_rows(out / "powered_cost_and_shading.csv", list(powered()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
