"""Independent material, commerce, repeat-customer and pasture qualification."""

from dataclasses import dataclass
from math import sqrt

YEARS = (2035, 2036)
CATEGORIES = ("chicken", "pork", "beef")


def lower_proportion(successes, original_customers, z=1.6448536269514722):
    if original_customers <= 0 or not 0 <= successes <= original_customers:
        return 0.0
    p = successes / original_customers
    variance = p * (1 - p) / original_customers + (z / (2 * original_customers)) ** 2
    return (p + z * z / (2 * original_customers) - z * sqrt(variance)) / (1 + z * z / original_customers)


@dataclass(frozen=True)
class Market:
    metro: str
    unaffiliated_sellers: tuple[str, ...]
    weeks_by_quarter: tuple[int, int, int, int]
    paid_matched_ratio: float

    def replenished(self):
        return (len(set(self.unaffiliated_sellers)) >= 2 and len(self.weeks_by_quarter) == 4
                and min(self.weeks_by_quarter) >= 8 and sum(self.weeks_by_quarter) >= 40)


@dataclass(frozen=True)
class CultivatedYear:
    year: int
    species: str
    channel: str
    cell_dry_solid_share: float
    cell_protein_share: float
    biomass_sold_kg: float
    pay_metros: frozenset[str]
    markets: tuple[Market, ...]
    upstream_suppliers: tuple[str, ...]
    national_share_lower_bound: float
    representative_ratio: float
    first_buyers: int
    paid_repeat_buyers: int
    lawful_audited_product_and_paid_receipts: bool

    def genuine(self):
        return (self.species in CATEGORIES and self.lawful_audited_product_and_paid_receipts
                and .50 <= self.cell_dry_solid_share <= 1 and .50 <= self.cell_protein_share <= 1)

    def legal_sales(self):
        return self.genuine() and self.biomass_sold_kg >= 100_000 and len(self.pay_metros) >= 5

    def covered(self):
        return {market.metro: market for market in self.markets
                if market.metro in self.pay_metros and market.replenished()}

    def ordinary(self, ratio=1.25, share=.01):
        markets = self.covered()
        return (self.legal_sales() and len(markets) >= 25 and len({m.metro for m in self.markets}) == len(self.markets)
                and len(set(self.upstream_suppliers)) >= 2 and share <= self.national_share_lower_bound <= 1
                and 0 < self.representative_ratio <= ratio
                and sum(0 < m.paid_matched_ratio <= ratio for m in markets.values()) >= 20
                and lower_proportion(self.paid_repeat_buyers, self.first_buyers) >= .30)

    def hybrid(self):
        stocked = {m.metro for m in self.markets if len(m.weeks_by_quarter) == 4 and sum(m.weeks_by_quarter) >= 40}
        return (self.species in CATEGORIES and self.lawful_audited_product_and_paid_receipts
                and .01 <= self.cell_dry_solid_share <= 1 and 0 <= self.cell_protein_share <= 1 and not self.genuine()
                and self.biomass_sold_kg >= 100_000 and len(stocked & self.pay_metros) >= 5)

    def specialty(self):
        return (self.genuine() and self.biomass_sold_kg >= 10_000 and len(self.pay_metros) >= 3
                and self.representative_ratio > 1)


@dataclass(frozen=True)
class PastureMarket:
    metro: str
    region: str
    sellers: tuple[str, ...]
    documented_pasture_paid_lb: float
    matched_ratio: float
    original_animals_lawfully_verified_half_days: bool


def qualifying_pasture(markets):
    return {m.metro: m for m in markets if m.original_animals_lawfully_verified_half_days
            and m.documented_pasture_paid_lb >= 500 and m.sellers}


def pasture(markets):
    verified = qualifying_pasture(markets)
    sellers_by_region = {region: {seller for m in verified.values() if m.region == str(region) for seller in m.sellers}
                         for region in range(4)}
    return (len({m.metro for m in markets}) == len(markets) and len(verified) >= 25
            and all(len(sellers) >= 4 for sellers in sellers_by_region.values())
            and sum(m.matched_ratio >= 1.25 for m in verified.values()) >= 20)


def same_scored_category(observations, gate):
    return (len(observations) == 2 and {row.year for row in observations} == set(YEARS)
            and len({(row.species, row.channel) for row in observations}) == 1
            and all(gate(row) for row in observations))
