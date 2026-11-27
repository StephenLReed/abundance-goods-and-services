"""Initial normalized project proof with separate gross phase spend."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Phase:
    sequence: int
    verified_usable_common_service: float
    overnight_allocated_cost_real_2025: float
    normalized_installed_cost_per_service_real_2025: float
    machine_price_saving_at_initial_quantities_per_service_real_2025: float
    sequential_commissioned_matched_and_ledger_verified: bool


@dataclass(frozen=True)
class Project:
    independent_controller: str
    us_primary_energy_or_compute_project: bool
    distinct_development_id: str
    phases: tuple[Phase, Phase, Phase]
    common_boundary_and_shared_assets_verified: bool

    def qualifies(self):
        if (not self.us_primary_energy_or_compute_project or not self.common_boundary_and_shared_assets_verified
                or tuple(p.sequence for p in self.phases) != (1, 2, 3)
                or any(not p.sequential_commissioned_matched_and_ledger_verified for p in self.phases)):
            return False
        if any(not (isfinite(p.verified_usable_common_service) and p.verified_usable_common_service > 0
                    and isfinite(p.overnight_allocated_cost_real_2025) and p.overnight_allocated_cost_real_2025 > 0
                    and isfinite(p.normalized_installed_cost_per_service_real_2025)
                    and p.normalized_installed_cost_per_service_real_2025 > 0
                    and isfinite(p.machine_price_saving_at_initial_quantities_per_service_real_2025))
               for p in self.phases):
            return False
        start, middle, last = self.phases
        total_service = sum(p.verified_usable_common_service for p in self.phases)
        initial = start.normalized_installed_cost_per_service_real_2025
        return (sum(p.overnight_allocated_cost_real_2025 for p in self.phases) >= 500_000_000
                and all(p.verified_usable_common_service >= .10 * total_service for p in self.phases)
                and middle.normalized_installed_cost_per_service_real_2025 <= .90 * initial
                and last.normalized_installed_cost_per_service_real_2025 <= .80 * initial
                and last.machine_price_saving_at_initial_quantities_per_service_real_2025 >= .05 * initial)


def qualifies(projects):
    credited = [p for p in projects if p.qualifies()]
    return any(a.independent_controller != b.independent_controller and a.distinct_development_id != b.distinct_development_id
               for index, a in enumerate(credited) for b in credited[index + 1:])
