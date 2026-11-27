"""Evidence gates for mowing, same-property survival and national-scale extrapolation."""

from dataclasses import dataclass

SCORED_YEARS = (2035, 2036)


@dataclass(frozen=True)
class LawnYear:
    property_id: str
    year: int
    original_eligible_and_complete: bool
    cuts: float
    baseline_cuts: float
    cover: float
    median_cm: float
    upper_cm: float
    planned_usable_days_loss: float

    def service(self):
        return (self.original_eligible_and_complete and 0 <= self.cuts
                and self.baseline_cuts >= 12 and .9 <= self.cover <= 1
                and 0 < self.median_cm <= 10 and self.median_cm <= self.upper_cm <= 15
                and self.planned_usable_days_loss <= .05)


@dataclass(frozen=True)
class Region:
    key: str
    climate: str
    plot_years: tuple[LawnYear, ...]
    fewer_cuts_lower: dict[int, float]
    adoption_lower: dict[int, float]
    less_human_work_lower: dict[int, float]
    representative_original_eligible_frame_verified: bool

    def matched(self, years):
        seasons = [{unit.property_id: unit for unit in self.plot_years if unit.year == y} for y in years]
        if not self.representative_original_eligible_frame_verified or len({(unit.property_id, unit.year) for unit in self.plot_years}) != len(self.plot_years):
            return ()
        original = set(seasons[0])
        if len(original) < 30 or any(set(season) != original for season in seasons):
            return ()
        return tuple(lawn for season in seasons for lawn in season.values())

    def half_fewer(self):
        plots = self.matched(SCORED_YEARS)
        return bool(plots) and all(lawn.service() for lawn in plots) and all(
            .5 <= self.fewer_cuts_lower.get(year, 0) <= 1 for year in SCORED_YEARS
        )

    def at_most(self, passes, years):
        plots = self.matched(years)
        return bool(plots) and all(lawn.service() and lawn.cuts <= passes for lawn in plots)

    def reach(self):
        return self.half_fewer() and all(.05 <= self.adoption_lower.get(year, 0) <= 1 for year in SCORED_YEARS)

    def half_labor(self):
        return self.half_fewer() and all(.5 <= self.less_human_work_lower.get(year, 0) <= 1 for year in SCORED_YEARS)


def two_regions(regions, gate):
    return len({r.key for r in regions if gate(r)}) >= 2 and {r.climate for r in regions if gate(r)} >= {"cool", "warm"}
