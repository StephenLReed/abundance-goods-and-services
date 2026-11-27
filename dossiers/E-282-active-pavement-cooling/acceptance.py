"""Retain original site-hours and require measured subsurface heat export."""

from dataclasses import dataclass
from fractions import Fraction
from importlib import import_module
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
parent = import_module("dossiers.E-211-outdoor-heat-mitigation-and-usable-public-space.acceptance")
MARKETS, YEARS = parent.MARKETS, parent.YEARS


@dataclass(frozen=True)
class Duty:
    market: str
    site: str
    year: int
    qualified_open_and_exporting_hours: Fraction
    documented_ordinary_operation: bool


@dataclass(frozen=True)
class ClimateYearMeter:
    independent_matched_on_off_and_boundary_records: bool
    verifies_dry_surface_condensation_drainage_and_access: bool
    net_heat_export_lower_kwh: Fraction
    heat_extraction_kwh: Fraction
    all_incremental_final_energy_kwh: Fraction
    adjacent_p90_utci_upper_change_c: Fraction
    checked_15_year_cost_ratio_at_4pct: Fraction

    def metered(self):
        return (self.independent_matched_on_off_and_boundary_records
                and self.verifies_dry_surface_condensation_drainage_and_access
                and 0 < self.net_heat_export_lower_kwh <= self.heat_extraction_kwh)

    def strict(self):
        return (self.metered() and self.all_incremental_final_energy_kwh>0
                and self.heat_extraction_kwh >= 3*self.all_incremental_final_energy_kwh
                and self.adjacent_p90_utci_upper_change_c <= Fraction(1,2)
                and 0 < self.checked_15_year_cost_ratio_at_4pct <= Fraction(3,2))


def evaluate(days, *, exact_calendar, frozen_roster, matched_contrasts, meters, duty,
             independently_verified_passive_same_wetness=None, passive_open_hours=None):
    days=list(days)
    duty=list(duty)
    climate_years={(m,y) for m in MARKETS for y in YEARS}
    expected={(m,s,y) for m,sites in frozen_roster.items() for s in sites for y in YEARS}
    original={(r.market,r.site,r.day) for r in days}
    if (set(frozen_roster)!=MARKETS or original!=exact_calendar or len(original)!=len(days)
            or set().union(*frozen_roster.values()) != {r.site for r in days}
            or sum(map(len,frozen_roster.values()))!=len({r.site for r in days})
            or any((r.market,r.site,r.day.year) not in expected for r in days)):
        raise ValueError("Preserve the original disjoint proof cohort, date frame and years.")
    contrast=parent.controls(days,frozen_roster,matched_contrasts,False)
    original_hours=dict.fromkeys(expected,Fraction(0))
    closed_hours=original_hours.copy()
    for rec in days:
        if rec.qualifies():
            key=(rec.market,rec.site,rec.day.year)
            original_hours[key]+=rec.scheduled_eligible_hours
            if rec.closed:
                closed_hours[key]+=rec.scheduled_eligible_hours
    service={ (r.market,r.site,r.year):r for r in duty }
    if not service.keys()<=expected or len(service)!=len(duty):
        raise ValueError("Submit at most one duty total per original venue-year.")
    for key,rec in service.items():
        if not 0<=rec.qualified_open_and_exporting_hours<=original_hours[key]-closed_hours[key]:
            raise ValueError("Concurrent open and exporting hours must be a subset of original eligible hours.")
    thermal=bool(contrast and all(c.components() for c in contrast))
    metered=thermal and set(meters)==climate_years and all(m.metered() for m in meters.values())
    recurring=(metered and set(service)==expected and all(
        service[k].documented_ordinary_operation and service[k].qualified_open_and_exporting_hours>=h*Fraction(4,5)
        for k,h in original_hours.items()))
    passive=parent.controls(days,frozen_roster,independently_verified_passive_same_wetness or {},False)
    passive_hours=passive_open_hours or {}
    passive_duty=(set(passive_hours)==expected and all(
        original_hours[k]*Fraction(4,5)<=h<=original_hours[k] for k,h in passive_hours.items()))
    return dict(three_thermal_components=thermal,qualified_active_extraction=metered,recurring_active=recurring,
                same_site_attendance=recurring and all(c.usable() for c in contrast),
                strict_plant=recurring and all(m.strict() for m in meters.values()),
                ordered_passive=bool(not recurring and passive and passive_duty and all(c.components() and
                    c.recurring_contract_ordinary_access_seating_and_refuge_verified for c in passive)))
