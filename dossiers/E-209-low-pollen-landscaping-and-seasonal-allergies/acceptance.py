"""Independent source, exposure, clinical and national attribution outcomes."""

from dataclasses import dataclass

YEARS = (2035, 2036)


@dataclass(frozen=True)
class MetroYear:
    year: int
    metro: str
    independent_operator: str
    nonadjacent_source_network: str
    source_reduction_lower: float
    other_allergen_increase_upper: float
    field_service_retained: bool
    paid_installations_and_maturity_verified: bool
    treated_clusters: int
    comparison_clusters: int
    exposure_reduction_lower: float
    clinical_symptom_days_reduction_lower: float
    comparable_exposure_and_causal_comparison: bool
    mature_eligible_area_share: float
    us_adult_share: float

    def source(self):
        return (.8 <= self.source_reduction_lower <= 1 and self.other_allergen_increase_upper <= .05
                and self.field_service_retained and self.paid_installations_and_maturity_verified)

    def exposure(self):
        return self.source() and min(self.treated_clusters, self.comparison_clusters) >= 2 and .30 <= self.exposure_reduction_lower <= 1

    def clinical(self):
        return self.exposure() and .20 <= self.clinical_symptom_days_reduction_lower <= 1 and self.comparable_exposure_and_causal_comparison

    def mature(self):
        return self.clinical() and .25 <= self.mature_eligible_area_share <= 1


def repeated_metros(records, passes):
    if len({(row.year, row.metro) for row in records}) != len(records):
        return ()
    stages = [{row.metro: row for row in records if row.year == year and passes(row)} for year in YEARS]
    identities = sorted(set(stages[0]) & set(stages[1]))
    return tuple(stages[1][key] for key in identities
                 if stages[0][key].independent_operator == stages[1][key].independent_operator
                 and stages[0][key].nonadjacent_source_network == stages[1][key].nonadjacent_source_network)


def local(records, passes):
    sites = repeated_metros(records, passes)
    return len({site.independent_operator for site in sites}) >= 3 and len({site.nonadjacent_source_network for site in sites}) >= 3


@dataclass(frozen=True)
class NationalYear:
    year: int
    baseline_burden: float
    observed_burden: float
    observed_95_upper: float
    joint_attributed_share_lower: float
    comparable_independent_national_sources_and_clinical_coverage: bool
    nhis_comparable_upper: float

    def passes(self):
        return (self.comparable_independent_national_sources_and_clinical_coverage
                and 0 <= self.observed_burden <= self.observed_95_upper < .05
                and self.baseline_burden > self.observed_burden
                and .50 < self.joint_attributed_share_lower <= 1)


def national(records):
    return len(records) == 2 and {record.year for record in records} == set(YEARS) and all(row.passes() for row in records)
