"""Initial original-tree cohort with independent branch and rootstock evidence."""

from dataclasses import dataclass

EXPECTED_YEARS={2035,2036}


@dataclass(frozen=True)
class CropYear:
    year: int
    fruit_counts_peach_plum_apricot: tuple[int,int,int]
    proof_same_living_rootstock_and_original_scions: bool

    def passes(self):
        return (len(self.fruit_counts_peach_plum_apricot)==3 and min(self.fruit_counts_peach_plum_apricot)>=3
                and self.proof_same_living_rootstock_and_original_scions)


@dataclass(frozen=True)
class Tree:
    original_id: str
    proof_retained_original_and_matched_retail_rootstock_profile: bool
    years: tuple[CropYear,...]

    def passes_both(self):
        return (self.proof_retained_original_and_matched_retail_rootstock_profile and len(self.years)==2
                and {y.year for y in self.years}==EXPECTED_YEARS and all(y.passes() for y in self.years))


@dataclass(frozen=True)
class Site:
    site: str
    climate_regime: str
    trees: tuple[Tree,...]
    independent_management_and_original_cohort_maturity_frozen: bool


def sustained(sites):
    trees=[t for site in sites for t in site.trees]
    return (len({s.site for s in sites})==len(sites)>=4 and len({s.climate_regime for s in sites})>=3
            and len({t.original_id for t in trees})==len(trees)>=40
            and all(s.independent_management_and_original_cohort_maturity_frozen and len(s.trees)>=8
                    and sum(t.passes_both() for t in s.trees)>=.5*len(s.trees) for s in sites))
