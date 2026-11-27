"""Dossier gates on the frozen original 20 ridge departures."""

from collections import Counter
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Departure:
    original_id: str
    day: date
    pilot: str
    group: str
    config: str
    licensed_site_authorized_craft_and_qualified_pilot: bool
    independent_terrain_minutes: float | None
    bounded_intervention_confirmed: bool
    immediate_override_and_degraded_mode_verified: bool


def qualifies(rows, selection_independently_verified, active=False):
    if len(rows) != 20 or not selection_independently_verified:
        return False
    days = Counter(row.day for row in rows)
    pilots = Counter(row.pilot for row in rows)
    if (len({row.original_id for row in rows}) != 20 or len(days) < 6 or len(pilots) < 10
            or any(n not in (3, 4) for n in days.values()) or max(pilots.values()) > 2
            or any(not date(2035, 10, 1) <= row.day <= date(2036, 9, 30) for row in rows)
            or any(not row.licensed_site_authorized_craft_and_qualified_pilot for row in rows)):
        return False
    if active and (len({row.config for row in rows}) != 1 or len({row.group for row in rows}) < 2):
        return False
    return sum(row.independent_terrain_minutes is not None and row.independent_terrain_minutes >= 10
               and (not active or row.bounded_intervention_confirmed
                    and row.immediate_override_and_degraded_mode_verified) for row in rows) >= 16
