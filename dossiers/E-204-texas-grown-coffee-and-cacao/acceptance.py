"""Keep Texas origin, independent buyer delivery and freeze recovery separate."""

from dataclasses import dataclass

CROPS = ("coffee", "cacao")
YEARS = (2035, 2036)


@dataclass(frozen=True)
class Shipment:
    crop: str
    harvest_year: int
    grower: str
    location: str
    buyer: str
    accepted_paid_kg: float
    documented_origin_and_quality: bool
    original_field_cohort: str = ""


def qualified_lots(lots, crop, year, *, texas=True):
    return tuple(lot for lot in lots if lot.crop == crop and lot.harvest_year == year
                 and lot.documented_origin_and_quality and lot.accepted_paid_kg > 0
                 and (lot.location == "Texas") == texas and lot.buyer and lot.grower)


def repeat(lots, crop, minimum=100, *, texas=True, single_grower=None):
    yearly = [qualified_lots(lots, crop, year, texas=texas) for year in YEARS]
    operations = set.intersection(*({lot.grower for lot in group} for group in yearly))
    if single_grower is not None:
        operations &= {single_grower}
    operating_lots = [tuple(lot for lot in group if lot.grower in operations) for group in yearly]
    return all(len({lot.buyer for lot in group}) >= 2
               and sum(lot.accepted_paid_kg for lot in group) >= minimum for group in operating_lots)


@dataclass(frozen=True)
class FieldCohort:
    key: str
    crop: str
    planted_year: int
    freeze_winter_end: int
    consecutive_day_hours_27f: tuple[float, float]
    minimum_f: float
    original_plants: int
    survivors_next_cycle: int
    canopy_calibrated_and_outdoor_without_active_heat: bool

    def passes(self):
        return (self.planted_year <= 2031 and 2032 <= self.freeze_winter_end <= 2034
                and len(self.consecutive_day_hours_27f) == 2 and min(self.consecutive_day_hours_27f) >= 6
                and self.minimum_f <= 23 and self.original_plants > 0
                and .7 * self.original_plants <= self.survivors_next_cycle <= self.original_plants
                and self.canopy_calibrated_and_outdoor_without_active_heat)


def freeze_repeat(lots, crop, cohorts):
    survivors = {cohort.key for cohort in cohorts if cohort.crop == crop and cohort.passes()}
    return repeat([lot for lot in lots if lot.original_field_cohort in survivors], crop)
