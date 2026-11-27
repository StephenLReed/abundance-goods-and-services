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


@dataclass(frozen=True)
class RetailChannel:
    independent_seller: str
    qualified_viable_ordinary_sales: int
    original_receipt_and_all_scions_first_interval_verified: bool


def retail(channels):
    return (len(channels)>=2 and len({c.independent_seller for c in channels})==len(channels)
            and all(c.qualified_viable_ordinary_sales>=20 and c.original_receipt_and_all_scions_first_interval_verified
                    for c in channels))


@dataclass(frozen=True)
class Landscape:
    original_property: str
    region: str
    nursery_or_installation_channel: str
    original_trees: tuple[Tree,...]
    ordinary_eligible_and_documented: bool


def ordinary_landscapes(properties):
    all_trees=[t.original_id for p in properties for t in p.original_trees]
    return (len({p.original_property for p in properties})==len(properties)>=50
            and len({p.region for p in properties})>=3
            and len({p.nursery_or_installation_channel for p in properties})>=2
            and len(set(all_trees))==len(all_trees)>=100
            and all(p.ordinary_eligible_and_documented and p.original_trees for p in properties)
            and sum(any(t.passes_both() for t in p.original_trees) for p in properties)>=.75*len(properties))


@dataclass(frozen=True)
class Reach:
    region: str
    original_distinct_eligible_sample: int
    adjusted_joint_lower_bound: float
    independently_defined_eligible_sampling_frame: bool


def broad(samples):
    return (len(samples)>=3 and len({r.region for r in samples})==len(samples)
            and all(r.original_distinct_eligible_sample>=500 and .05<=r.adjusted_joint_lower_bound<=1
                    and r.independently_defined_eligible_sampling_frame for r in samples))


def ripe_window(intervals, span=7):
    """Inclusive observed ripe intervals, one per verified fruit type."""
    return (len(intervals)==3 and all(start<=end for start,end in intervals)
            and max(start for start,end in intervals)-min(end for start,end in intervals)<span)


@dataclass(frozen=True)
class SharedWindow:
    site: str
    year: int
    original_trees: int
    independently_timed_all_three_within_7_days: int


def short_windows(records):
    cohorts={}
    for r in records:
        key=(r.site,r.year)
        if key in cohorts or r.year not in EXPECTED_YEARS:
            return False
        cohorts[key]=(r.original_trees>0 and .2*r.original_trees
                      <=r.independently_timed_all_three_within_7_days<=r.original_trees)
    return sum(all(cohorts.get((site,year),False) for year in EXPECTED_YEARS) for site in {r.site for r in records})>=2
