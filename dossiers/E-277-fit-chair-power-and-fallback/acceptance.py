"""Evaluate powered domestic furniture and passive operation in the original chairs."""

from dataclasses import dataclass
from datetime import date

CUTOFF=date(2036,12,31)


@dataclass(frozen=True)
class Cycle:
    original_order: int
    occupied_task_complete: bool
    independently_metered: bool
    power_route_verified: bool
    ready_for_scheduled_successor: bool

    def passes(self):
        return (self.occupied_task_complete and self.independently_metered and self.power_route_verified
                and self.ready_for_scheduled_successor)


@dataclass(frozen=True)
class Installation:
    home: str
    provider: str
    route: str
    beginning: date
    ending: date
    paid_occupied_us: bool
    independent_ordinary_offer: bool
    accepted_route_approval: bool
    heat_lower_w: float
    cooling_lower_w: float
    support_stiffness_difference: float
    support_geometry_degrees: float
    physically_verified_support: bool
    cycles: tuple[Cycle,...]
    phase_is_continuous_eight_weeks: bool
    representative_eight_hour_duty_released: bool
    actual_net_input_under_occupied_duty: bool
    representative_floor_and_buffer_audit: bool
    mounted_dock_and_missed_charge_recovery: bool
    all_power_removed_under_test: bool
    all_states_safely_supported_with_local_egress: bool
    safe_reconnection_while_occupied: bool
    comfort_out_of_seven: int
    matched_manual_comfort: int
    normal_tasks_and_access_ok: bool

    def powered(self):
        if self.route=="floor":
            return self.actual_net_input_under_occupied_duty and self.representative_floor_and_buffer_audit
        if self.route=="dock":
            return self.mounted_dock_and_missed_charge_recovery
        return self.route=="manual"

    def six_months(self):
        months=(self.ending.year-self.beginning.year)*12+self.ending.month-self.beginning.month
        return months>6 or months==6 and self.ending.day>=self.beginning.day

    def valid(self):
        original=self.cycles[:40]
        return (self.paid_occupied_us and self.independent_ordinary_offer and self.accepted_route_approval
                and self.ending<=CUTOFF and self.six_months()
                and self.heat_lower_w>=10 and self.cooling_lower_w>=10 and self.physically_verified_support
                and (self.support_stiffness_difference>=.15 or self.support_geometry_degrees>=5)
                and self.powered() and self.phase_is_continuous_eight_weeks
                and self.representative_eight_hour_duty_released and len(original)==40
                and all(event.original_order==i for i,event in enumerate(original,1))
                and sum(event.passes() for event in original)>=36
                and self.all_power_removed_under_test and self.all_states_safely_supported_with_local_egress
                and self.safe_reconnection_while_occupied and self.normal_tasks_and_access_ok)

    def comfort(self):
        return 5<=self.comfort_out_of_seven<=7 and 1<=self.matched_manual_comfort<=7 and (
            self.matched_manual_comfort-self.comfort_out_of_seven<=1)


def main_cohort(homes,route):
    original=homes[:20]
    operators={h.provider for h in original}
    if (len(original)!=20 or len({h.home for h in original})!=20 or len(operators)!=2
            or any(sum(h.provider==p for h in original)!=10 for p in operators)):
        return False
    return (all(h.route==route and h.valid() for h in original)
            and sum(h.comfort() for h in original)>=18)
