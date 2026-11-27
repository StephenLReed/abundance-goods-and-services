"""Score geographically weighted continuous practical food coverage and legal scope."""

from dataclasses import dataclass

DIVISIONS = {"NE", "MA", "ENC", "WNC", "SA", "ESC", "WSC", "MT", "PAC"}
TERRITORIES = {"PR", "GU", "VI", "AS", "MP"}


@dataclass(frozen=True)
class Region:
    geography: str
    original_weight: int
    continuously_eligible_and_covered_lower: float
    continuously_eligible_and_covered_upper: float
    independently_checked_12_original_months_and_nutrition: bool
    emergency_substitute_and_offline_paths: bool


def verdict(regions, funded_all_months_and_no_scheduled_lapse, *, coverage=.8, every_territory=False):
    expected = DIVISIONS | TERRITORIES
    if len(regions) != len(expected) or {r.geography for r in regions} != expected:
        return "unresolved"
    if any(not (r.original_weight > 0 and 0 <= r.continuously_eligible_and_covered_lower
                <= r.continuously_eligible_and_covered_upper <= 1
                and r.independently_checked_12_original_months_and_nutrition
                and r.emergency_substitute_and_offline_paths) for r in regions):
        return "unresolved"
    if not funded_all_months_and_no_scheduled_lapse:
        return "fails"
    total = sum(r.original_weight for r in regions)
    lower = sum(r.original_weight * r.continuously_eligible_and_covered_lower for r in regions) / total
    upper = sum(r.original_weight * r.continuously_eligible_and_covered_upper for r in regions) / total
    subregions = regions if every_territory else [r for r in regions if r.geography in DIVISIONS]
    if upper < coverage or any(r.continuously_eligible_and_covered_upper < .5 for r in subregions):
        return "fails"
    if lower >= coverage and all(r.continuously_eligible_and_covered_lower >= .5 for r in subregions):
        return "qualifies"
    return "unresolved"
