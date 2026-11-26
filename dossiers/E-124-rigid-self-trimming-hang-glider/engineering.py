"""Initial geometry, modest mass sensitivity, and one source forecast replay."""

from itertools import product
from math import sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/rigid-self-trimming-hang-glider")
GRAVITY = 9.80665


def geometry():
    for span, area in product((13, 13.5, 14), (14, 15, 16)):
        yield {"wing_span_m": span, "main_wing_area_m2": area,
               "main_wing_geometric_aspect_ratio": round(span**2 / area, 4),
               "span_average_chord_m": round(area / span, 4)}


def equilibrium():
    for mass, density, assumed_cl in product((100, 120, 125, 150, 160, 165), (1.0, 1.10, 1.225), (1.05, 1.30, 1.55)):
        load = mass * GRAVITY / 15
        speed = sqrt(2 * load / (density * assumed_cl))
        yield {"assumed_all_up_mass_kg": mass, "assumed_air_density_kg_m3": density, "assumed_lift_coefficient": assumed_cl,
               "area_m2": 15, "loading_n_m2": round(load, 4),
               "computed_equilibrium_speed_knots_not_operating_guidance": round(speed * 3600 / 1852, 4)}
