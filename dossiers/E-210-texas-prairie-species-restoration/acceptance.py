"""Qualify new and returning Texas prairie populations on original landscapes."""

from dataclasses import dataclass

TAXA = {"bison": 25, "attwater": 20}
RECENT = (2035, 2036)


@dataclass(frozen=True)
class PrairieYear:
    year: int
    lower_resident_adults: int
    spring_and_later_use_documented: bool
    intentional_additions: int


@dataclass(frozen=True)
class Population:
    site: str
    taxon: str
    valid_historic_range_and_operating_authority: bool
    original_candidate_absence_all_2024_to_2026: bool
    original_minimum_cohort_detection_probability: float
    seasonal: tuple[PrairieYear, ...]
    subsequent_stage_recruits_by_birth_year: dict[int, int]
    self_replacement_supported_without_immigration: bool

    def seasons(self, years):
        selected = {row.year: row for row in self.seasonal if row.year in years}
        if len({row.year for row in self.seasonal}) != len(self.seasonal) or set(years) != set(selected):
            return ()
        return tuple(selected[y] for y in years)

    def sustained(self, years=RECENT):
        selected = self.seasons(years)
        return (bool(selected) and self.valid_historic_range_and_operating_authority and self.taxon in TAXA
                and all(row.spring_and_later_use_documented and row.lower_resident_adults >= TAXA[self.taxon]
                        for row in selected))

    def additional(self):
        return (self.sustained() and self.original_candidate_absence_all_2024_to_2026
                and .90 <= self.original_minimum_cohort_detection_probability <= 1)

    def recruits(self):
        return self.additional() and all(self.subsequent_stage_recruits_by_birth_year.get(y, 0) >=
                                         (5 if self.taxon == "bison" else 10) for y in (2034, 2035))

    def persists(self):
        years = tuple(range(2032, 2037))
        if not self.recruits() or not self.sustained(years):
            return False
        selected = self.seasons(years)
        return (all(row.intentional_additions == 0 for row in selected)
                and selected[-1].lower_resident_adults >= .90 * selected[0].lower_resident_adults
                and self.self_replacement_supported_without_immigration)


def shared_site(populations, verified_joint_acres, gate):
    return any(
        {p.taxon for p in populations if p.site == site and gate(p)} >= TAXA.keys()
        for site, acres in verified_joint_acres.items() if acres >= 5000
    )
