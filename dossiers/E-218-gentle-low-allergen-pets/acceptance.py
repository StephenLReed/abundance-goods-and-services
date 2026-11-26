"""Verify household exposure, clinical effect, animal behavior and repeated ownership."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from math import isfinite

CUTOFF=date(2038,9,30)
OBSERVATION_END=date(2036,12,31)
KINDS={"qualified_line","ordinary_pet_support"}
SPECIES={"cat","dog"}


def valid_fraction(value):
    return isfinite(value) and 0<=value<=1


@dataclass(frozen=True)
class Replication:
    species: str
    route: str
    population_id: str
    independent_study_id: str
    independent_site_group: str
    independently_verified_no_shared_primary_participants_or_animals: bool
    audited_applies_to_verified_same_line_or_programme_population: bool
    followup_complete_through: date
    published_for_review: date
    verified_followup_months: int
    animals_in_behavior_denominator: int
    safe_contact_animals: int
    exposure_homes: int
    sensitized_adults: int
    independently_audited_comparators_measures_matching_and_lower95: bool
    appropriate_safeguards_with_dropouts_and_welfare_audited: bool
    meaningful_worsening_on_other_allergens_medication_or_safety: bool
    concerning_behavior_reduction_lower95: float
    safe_contact_proportion_lower95: float
    occupied_air_reduction_lower95: float
    settled_dust_reduction_lower95: float
    combined_symptom_and_rescue_medication_reduction_lower95: float
    relative_minimum_important_symptom_difference: float

    def qualifies(self):
        measures=(self.concerning_behavior_reduction_lower95,self.safe_contact_proportion_lower95,
                  self.occupied_air_reduction_lower95,self.settled_dust_reduction_lower95,
                  self.combined_symptom_and_rescue_medication_reduction_lower95,
                  self.relative_minimum_important_symptom_difference)
        return (self.species in SPECIES and self.route in KINDS
                and bool(self.population_id and self.independent_study_id and self.independent_site_group)
                and self.followup_complete_through<=min(OBSERVATION_END,self.published_for_review)
                and self.published_for_review<=CUTOFF and self.verified_followup_months>=6
                and self.animals_in_behavior_denominator>0 and self.exposure_homes>0 and self.sensitized_adults>0
                and 0<=self.safe_contact_animals<=self.animals_in_behavior_denominator
                and self.independently_audited_comparators_measures_matching_and_lower95
                and self.appropriate_safeguards_with_dropouts_and_welfare_audited
                and self.audited_applies_to_verified_same_line_or_programme_population
                and not self.meaningful_worsening_on_other_allergens_medication_or_safety
                and all(valid_fraction(x) for x in measures)
                and self.concerning_behavior_reduction_lower95>=.25
                and .90<=self.safe_contact_proportion_lower95<=self.safe_contact_animals/self.animals_in_behavior_denominator
                and min(self.occupied_air_reduction_lower95,self.settled_dust_reduction_lower95)>=.30
                and self.combined_symptom_and_rescue_medication_reduction_lower95
                >=max(.20,self.relative_minimum_important_symptom_difference))


@dataclass(frozen=True)
class Ownership:
    species: str
    route: str
    population_id: str
    at_year_end: date
    published_for_review: date
    owners_in_us_estimate: int
    qualified_us_homes_estimate: int
    independent_lower95_proportion: float
    representative_weighted_or_census_verified: bool
    occupants_species_identity_lineage_and_no_ineligible_same_species_animals_audited: bool
    ongoing_support_at_least_six_months_audited: bool = False

    def valid(self):
        return (self.species in SPECIES and self.route in KINDS and bool(self.population_id)
                and self.at_year_end in (date(2035,12,31),date(2036,12,31))
                and self.at_year_end<=self.published_for_review<=CUTOFF
                and self.owners_in_us_estimate>0
                and 0<=self.qualified_us_homes_estimate<=self.owners_in_us_estimate
                and valid_fraction(self.independent_lower95_proportion)
                and self.independent_lower95_proportion<=self.qualified_us_homes_estimate/self.owners_in_us_estimate
                and self.representative_weighted_or_census_verified
                and self.occupants_species_identity_lineage_and_no_ineligible_same_species_animals_audited
                and (self.route=="qualified_line" or self.ongoing_support_at_least_six_months_audited))


def key(record):
    return record.species,record.route,record.population_id


def resolve(replicates, annual, *, evidence_complete=False):
    identifiers=[(key(r),r.independent_study_id) for r in replicates]
    ownership_ids=[(key(r),r.at_year_end) for r in annual]
    if len(set(identifiers))!=len(identifiers) or len(set(ownership_ids))!=len(ownership_ids):
        raise ValueError("Record each study and representative annual ownership result once per population.")
    qualified=defaultdict(set)
    for r in replicates:
        if r.qualifies() and r.independently_verified_no_shared_primary_participants_or_animals:
            qualified[key(r)].add(r.independent_site_group)
    population=[k for k,sites in qualified.items() if len(sites)>=2]
    snapshots=defaultdict(list)
    for r in annual:
        if key(r) in population and r.valid():
            snapshots[key(r)].append(r)
    result={}
    for scope,threshold in (("early",None),("one_pct",.01),("five_pct",.05),("ten_pct",.10)):
        result[scope]=sorted(k for k, years in snapshots.items() if len(years)==2 and all(
            (year.qualified_us_homes_estimate>=10000 and year.independent_lower95_proportion*year.owners_in_us_estimate>=10000
             if threshold is None else
             year.independent_lower95_proportion>=threshold) for year in years))
    common_line_species={k[0] for k in result["five_pct"] if k[1]=="qualified_line"}
    common_support_species={k[0] for k in result["five_pct"] if k[1]=="ordinary_pet_support"}
    if common_line_species:
        ordered="qualified_line"
    elif not evidence_complete:
        ordered="unresolved"
    else:
        ordered="ordinary_pet_support" if common_support_species else "neither_verified"
    return dict(qualified_populations=sorted(population),results=result,both_species_common=common_line_species==SPECIES,
                common_line_species=sorted(common_line_species),common_ordinary_pet_support=sorted(common_support_species),
                ordered_common=ordered)
