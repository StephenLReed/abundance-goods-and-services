"""Physics sensitivity at the size of the approved E-125 comparison."""

from itertools import product
from math import atan, cos, sin
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/integrated-electric-mountain-bike")
G = 9.80665


def forecast():
    names = {
        "core": "core drivetrain", "core and cockpit/saddle": "clean cockpit and trail saddle",
        "plus lift mitigation": "factory anti-lift", "full stock conjunction": "full factory default bundle",
        "selectable-or-default descent cutoff": "selectable or default cutoff",
        "full with literally concealed brake hoses": "full with hidden brake hoses",
        "full without a visible display": "full with no visible display",
        "ordered ordinary stock alternative": "other ordinary stock configurations, ordered",
        "residual": "residual",
    }
    for line in (SOURCE / "MB00-sizing-replay.txt").read_text().splitlines():
        if not line.startswith(("Slow:", "Central:", "Rapid:")):
            continue
        track, framed = line.split(": ", 1)
        for segment in framed.rstrip(".").split("; "):
            title, value = re.match(r"^(.*?)\s+([0-9.]+)%$", segment).groups()
            yield {"track": track.lower(), "endpoint": names[title], "probability_pct": float(value)}


def climb():
    for mass, ft, efficiency, share in product((85, 105, 130), (400, 800, 1200), (0.68, 0.75, 0.82), (0.5, 0.7)):
        elevation_work = mass * G * ft / 3600
        battery_wh = elevation_work * 1.20 * share / efficiency
        yield {"combined_mass_kg": mass, "elevation_gain_m": ft, "electrical_to_wheel_efficiency": efficiency,
               "motor_share_of_system_work": share, "gravity_mechanical_wh": round(elevation_work, 3),
               "battery_energy_used_wh": round(battery_wh, 3), "fraction_800wh_pack": round(battery_wh / 800, 4)}


def axle():
    for grade, height, offset in product((0, 4, 10, 15, 22), (0.85, 0.95, 1.10), (0.55, 0.62, 0.70)):
        angle = atan(grade / 100)
        limit = offset / height * cos(angle) - sin(angle)
        yield {"drop_percent": grade, "com_height_normal_to_trail_m": height,
               "com_distance_uphill_along_trail_from_front_contact_m": offset,
               "model_net_deceleration_g_rear_unload_no_dynamic_effect": round(limit, 5)}
