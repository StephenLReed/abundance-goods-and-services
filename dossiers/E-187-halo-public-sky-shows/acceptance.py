"""Verify authenticated show records, without an operator or spacecraft interface."""

from dataclasses import dataclass, replace
from datetime import date
from itertools import combinations

START = date(2036, 10, 1)
END = date(2036, 12, 15)
SNAPSHOT = date(2036, 9, 30)


@dataclass(frozen=True)
class Fleet:
    day: date
    eligible: frozenset[str]
    independent_e008: bool
    eight_plane_verified: bool = False


@dataclass(frozen=True)
class Observation:
    site: str
    points: frozenset[str]
    field_deg: float
    elevation_deg: float
    faintest_v: float | None
    continuous_seconds: float
    within_tolerance: int
    original_timestamps: int
    original_blind_observers: int
    correct: int
    control_original: int
    control_false: int
    controls_resolved: bool
    authenticated_protocol: bool

    def qualifies(self, orbital):
        return (self.authenticated_protocol and self.controls_resolved and len(self.points) >= 12
                and 0 < self.field_deg <= 30 and self.elevation_deg >= 25
                and (not orbital or self.faintest_v is not None and self.faintest_v <= 4.5)
                and self.continuous_seconds >= 8 and self.original_timestamps > 0
                and .9 * self.original_timestamps <= self.within_tolerance <= self.original_timestamps
                and self.original_blind_observers >= 50
                and .75 * self.original_blind_observers <= self.correct <= self.original_blind_observers
                and self.control_original > 0 and 0 <= self.control_false <= .1 * self.control_original)


@dataclass(frozen=True)
class Stage:
    form: str
    start_second: int
    end_second: int
    cross_track_deg: float
    attribution: bool
    controlled_change: bool
    observations: tuple[Observation, ...]

    def qualifies(self, sites, eligible, orbital):
        measured = {o.site: o for o in self.observations}
        if (len(measured) != len(self.observations) or not self.form
                or not 0 <= self.start_second <= self.end_second - 8 <= 892
                or self.cross_track_deg < 2 or not self.attribution or not self.controlled_change
                or not all(site in measured and measured[site].qualifies(orbital) for site in sites)):
            return False
        points = set.intersection(*(set(measured[site].points) for site in sites))
        if eligible is not None:
            points.intersection_update(eligible)
        return len(points) >= 12


@dataclass(frozen=True)
class Show:
    original_id: str
    mode: str
    original_date: date
    actual_date: date
    registered_backups: tuple[date, ...]
    attendees: int
    primary_site: str
    secondary_site: str
    site_distance_km: float
    permission_and_independent_log: bool
    stages: tuple[Stage, ...]
    other_orbital_eligible: frozenset[str] = frozenset()
    third_site: str = ""
    third_distance_km: float = 0
    astronomy_valid: bool = False

    def qualifies(self, fleet=None, wide=False):
        if (not self.permission_and_independent_log or not self.original_id or self.attendees < 100
                or not START <= self.original_date <= END or not START <= self.actual_date <= END
                or self.actual_date not in (self.original_date, *self.registered_backups)
                or self.primary_site == self.secondary_site or self.site_distance_km < 1):
            return False
        sites = (self.primary_site, self.secondary_site)
        if wide:
            if not self.astronomy_valid or self.third_distance_km < 20 or self.third_site in (*sites, ""):
                return False
            sites += (self.third_site,)
        orbital = self.mode in {"halo", "other_orbital"}
        if self.mode == "halo":
            if not fleet or fleet.day != self.actual_date or not fleet.independent_e008:
                return False
            eligible = fleet.eligible
        else:
            eligible = self.other_orbital_eligible if orbital else None
        valid = [s for s in self.stages if s.qualifies(sites, eligible, orbital)]
        return any(a.form != b.form and (a.end_second <= b.start_second or b.end_second <= a.start_second)
                   for a, b in combinations(valid, 2))


def qualified_pairs(shows, snapshots, mode, minimum=10000, planes=False, wide=False):
    fleets = {x.day: x for x in snapshots}
    registered_shows = tuple(shows)
    original_ids = [s.original_id for s in registered_shows]
    if (len(fleets) != len(snapshots) or len(set(original_ids)) != len(original_ids)
            or mode not in {"halo", "other_orbital", "aerial", "projection"}):
        return set()
    if mode == "halo":
        baseline = fleets.get(SNAPSHOT)
        if not baseline or not baseline.independent_e008 or len(baseline.eligible) < minimum:
            return set()

    def eligible(show):
        fleet = fleets.get(show.actual_date)
        if mode == "halo" and (fleet is None or len(fleet.eligible) < minimum
                               or planes and not fleet.eight_plane_verified):
            return False
        return show.mode == mode and show.qualifies(fleet, wide)

    valid = [s for s in registered_shows if eligible(s)]
    return {tuple(sorted((a.original_id, b.original_id))) for a, b in combinations(valid, 2)
            if abs((a.actual_date - b.actual_date).days) >= 28}


def fixture(mode="halo", counts=(11240, 11150, 11090), recognition=42, attendees=140, wide=False):
    """Create synthetic cases with an originally registered pair of shows."""
    points = frozenset(f"S{i}" for i in range(14))
    shows, snapshots = [], []
    for i, (month, day) in enumerate(((10, 10), (11, 14)), 1):
        actual = date(2036, month, day)
        sites = ("east", "west", "observatory") if wide else ("east", "west")
        seen = tuple(Observation(site, points, 29, 27, 4.3 if mode in {"halo", "other_orbital"} else None,
                                 9, 94, 100, 50, recognition, 50, 3, True, True) for site in sites)
        stages = (Stage("form-one", 40, 53, 2.4, True, True, seen),
                  Stage("form-two", 490, 505, 2.1, True, True, seen))
        shows.append(Show(f"{mode}-{i}", mode, actual, actual, (), attendees, sites[0], sites[1], 1.3, True, stages,
                          points if mode == "other_orbital" else frozenset(),
                          "observatory" if wide else "", 23 if wide else 0, wide))
        snapshots.append(Fleet(actual, frozenset(f"S{j}" for j in range(counts[i])), True, True))
    baseline = Fleet(SNAPSHOT, frozenset(f"S{i}" for i in range(counts[0])), True)
    return shows, [baseline, *snapshots]


def self_test():
    shows, fleets = fixture(wide=True)
    assert qualified_pairs(shows, fleets, "halo", minimum=11000, planes=True, wide=True)
    assert not qualified_pairs(shows, [replace(fleets[0], day=date(2036, 10, 1)), *fleets[1:]], "halo")
    assert not qualified_pairs(shows, [fleets[0], replace(fleets[1], eligible=frozenset(
        f"S{i}" for i in range(5, 11005))), fleets[2]], "halo")
    assert not qualified_pairs([shows[0], replace(shows[1], original_id=shows[0].original_id)], fleets, "halo")
    assert not qualified_pairs([shows[0], replace(shows[1], third_distance_km=19.99)], fleets, "halo", wide=True)
    assert not qualified_pairs([shows[0], replace(shows[1], site_distance_km=.99)], fleets, "halo")
    for observed in (replace(shows[1].stages[0].observations[0], correct=37),
                     replace(shows[1].stages[0].observations[0], within_tolerance=89),
                     replace(shows[1].stages[0].observations[0], control_false=6),
                     replace(shows[1].stages[0].observations[0], faintest_v=4.51)):
        stage = replace(shows[1].stages[0], observations=(observed, *shows[1].stages[0].observations[1:]))
        assert not qualified_pairs([shows[0], replace(shows[1], stages=(stage, shows[1].stages[1]))], fleets, "halo")
    assert not qualified_pairs([shows[0], replace(shows[1], stages=(
        replace(shows[1].stages[0], controlled_change=False), shows[1].stages[1]))], fleets, "halo")
    fallback = date(2036, 11, 6)
    shifted = replace(shows[1], actual_date=fallback, registered_backups=(fallback,))
    assert not qualified_pairs([shows[0], shifted], [*fleets[:2], replace(fleets[2], day=fallback)], "halo")
    aerial, _ = fixture("aerial", recognition=38, attendees=100)
    assert qualified_pairs(aerial, (), "aerial")
    assert not qualified_pairs(aerial, (), "halo")


if __name__ == "__main__":
    self_test()
