"""Classify independently verified control changes and actual service continuity."""

from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass(frozen=True)
class Event:
    first_market_event: bool
    first_taken_date: date
    active_satellites: int
    operating_jurisdictions: int
    prior_foreign_site_material_and_operational: bool
    us_controller_verified: bool
    compulsory_host_state_authority_transfer: bool
    actual_exercise_of_transferred_control: bool
    operational_state_control_days_without_formal_transfer: int
    licensing_restriction_independent: bool
    externally_verified_exact_fleet: bool
    prior_operator_compelled_out: bool = False

    def eligible(self):
        return (self.first_market_event and date(2027, 1, 1) <= self.first_taken_date <= date(2036, 9, 30)
                and self.active_satellites >= 100 and self.operating_jurisdictions >= 2
                and self.prior_foreign_site_material_and_operational and self.us_controller_verified)

    def formal(self):
        return self.eligible() and self.compulsory_host_state_authority_transfer and self.actual_exercise_of_transferred_control

    def de_facto(self):
        return (self.eligible() and not self.compulsory_host_state_authority_transfer
                and self.prior_operator_compelled_out and self.actual_exercise_of_transferred_control
                and self.operational_state_control_days_without_formal_transfer >= 30)


@dataclass(frozen=True)
class Hour:
    elapsed: int
    customer_class: str
    normal_demand_frozen: float
    independently_usable_delivery: float | None


def consequence(hours, classes, ninety_day_baseline_and_cause_verified):
    if not classes or not ninety_day_baseline_and_cause_verified:
        return "unresolved"
    by_cell = {(h.elapsed, h.customer_class): h for h in hours}
    if (len(by_cell) != len(hours) or set(by_cell) != {(i, c) for i in range(168) for c in classes}
            or any(not (isfinite(h.normal_demand_frozen) and h.normal_demand_frozen > 0
                        and h.independently_usable_delivery is not None and isfinite(h.independently_usable_delivery)
                        and 0 <= h.independently_usable_delivery <= h.normal_demand_frozen) for h in hours)):
        return "unresolved"
    aggregate_ratios = []
    by_class = []
    for start in range(145):
        totals = []
        for customer_class in classes:
            window = [by_cell[t, customer_class] for t in range(start, start + 24)]
            base = sum(h.normal_demand_frozen for h in window)
            using = sum(h.independently_usable_delivery for h in window)
            totals.append((using, base))
            by_class.append(using / base)
        aggregate_ratios.append(sum(a for a, _ in totals) / sum(b for _, b in totals))
    if min(aggregate_ratios) <= .90:
        return "loss"
    if min(by_class) >= .90:
        return "preserved"
    return "incomplete_class_coverage"
