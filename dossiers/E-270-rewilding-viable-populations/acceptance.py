"""Regional restoration, independent breeding evidence and no-addition persistence."""

from dataclasses import dataclass

CORE_YEARS = (2034, 2035, 2036)
PERSISTENCE_YEARS = (2032, 2033, *CORE_YEARS)


@dataclass(frozen=True)
class Landscape:
    original_id: str
    frozen_acres: float
    approved_region_and_landholder_consent: bool
    registered_by_2030_before_intervention: bool
    island: str = ""

    def established(self):
        return (self.approved_region_and_landholder_consent and self.registered_by_2030_before_intervention
                and (self.frozen_acres >= 5000 if not self.island else self.island in {"Palmyra", "Guam"}))


@dataclass(frozen=True)
class SeasonalCount:
    year: int
    adults_lower: int
    breeding_and_later_occupancy: bool
    intentional_additions: int


@dataclass(frozen=True)
class Taxon:
    identifier: str
    enrolled_region: str
    prior_independently_verified_native_occupancy: bool
    qualified_absence_for_all_2024_26: bool
    probability_of_detecting_threshold_cohort: float
    authorized_extant_lineage_and_permission: bool
    higher_species_minimum: int
    counts: tuple[SeasonalCount, ...]
    known_breeding_groups: int
    known_unrelated_lineages: int
    original_cohort_recruits: dict[str, int]
    final_to_initial_adults_lower: float
    five_year_final_to_initial_adults_lower: float
    cumulative_local_replacements_minus_deaths_and_exits_lower: float
    immigration_separately_recorded_and_excluded: bool

    def observed(self, years):
        window = {item.year: item for item in self.counts if item.year in years}
        if len({item.year for item in self.counts}) != len(self.counts) or set(years) != set(window):
            return ()
        eligible = tuple(window[y] for y in years)
        return eligible if all(row.breeding_and_later_occupancy and row.adults_lower >= max(20, self.higher_species_minimum)
                               for row in eligible) else ()

    def resident_fitness(self, landscape):
        return bool(landscape.established() and landscape.original_id == self.enrolled_region
                    and self.authorized_extant_lineage_and_permission and self.observed(CORE_YEARS)
                    and min(self.known_breeding_groups, self.known_unrelated_lineages) >= 3
                    and sum(n >= 3 for n in self.original_cohort_recruits.values()) >= 2
                    and self.final_to_initial_adults_lower >= .85)

    def viable(self, landscape):
        if not self.resident_fitness(landscape):
            return False
        if landscape.island:
            return self.identifier == "sihek" and (landscape.island == "Palmyra" or self.prior_independently_verified_native_occupancy)
        return (self.prior_independently_verified_native_occupancy and self.qualified_absence_for_all_2024_26
                and .90 <= self.probability_of_detecting_threshold_cohort <= 1)

    def self_replacing(self, landscape):
        seasons = self.observed(PERSISTENCE_YEARS)
        return (self.viable(landscape) and bool(seasons) and self.five_year_final_to_initial_adults_lower >= .85
                and all(item.intentional_additions == 0 for item in seasons)
                and self.immigration_separately_recorded_and_excluded
                and self.cumulative_local_replacements_minus_deaths_and_exits_lower >= 0)


def same_region_count(taxa, landscape, gate):
    return len({item.identifier for item in taxa if gate(item, landscape)})
