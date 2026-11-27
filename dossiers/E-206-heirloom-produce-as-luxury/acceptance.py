"""Score recurring paid use and independently matched heritage premiums."""

from dataclasses import dataclass

YEARS = (2035, 2036)
CROPS = ("tomato", "true_yam", "rice")


@dataclass(frozen=True)
class MarketYear:
    year: int
    metro: str
    division: str
    seller_weeks: dict[str, int]
    transactions: int
    paid_usable_lb: float
    distinct_returning_buyers: int
    matched_median_ratio: float
    grade_channel_and_paid_receipts_verified: bool

    def passes(self):
        return (len([weeks for weeks in self.seller_weeks.values() if 6 <= weeks <= 8]) >= 2
                and self.transactions >= 30 and self.paid_usable_lb >= 100
                and self.distinct_returning_buyers >= 10 and self.grade_channel_and_paid_receipts_verified)


@dataclass(frozen=True)
class CropPanel:
    crop: str
    true_class_and_independent_identity_verified: bool
    historic_record_year: int
    markets: tuple[MarketYear, ...]
    clustered_lower_ratio: dict[int, float]
    national_share_lower_bound: dict[int, float]

    def qualifies(self, *, heirloom=True):
        if (self.crop not in CROPS or not self.true_class_and_independent_identity_verified
                or (heirloom and self.historic_record_year > min(YEARS) - 50)
                or any(self.clustered_lower_ratio.get(year, 0) < 1.25 for year in YEARS)):
            return False
        original_keys = {(record.year, record.metro) for record in self.markets}
        if len(original_keys) != len(self.markets):
            return False
        annual = [{record.metro: record for record in self.markets if record.year == year and record.passes()}
                  for year in YEARS]
        same = set.intersection(*(set(panel) for panel in annual))
        divisions = {annual[0][metro].division for metro in same
                     if annual[0][metro].division == annual[1][metro].division}
        repeated_premium = [metro for metro in same
                            if all(panel[metro].matched_median_ratio >= 1.25 for panel in annual)]
        return len(same) >= 10 and len(divisions) >= 3 and len(repeated_premium) >= 8

    def qualifies_at_scale(self):
        return self.qualifies() and all(.01 <= self.national_share_lower_bound.get(year, 0) <= 1 for year in YEARS)
