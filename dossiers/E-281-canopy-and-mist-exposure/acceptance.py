"""Verify matched exposure, missing data and original outdoor operation."""

from dataclasses import dataclass
from fractions import Fraction
from importlib import import_module
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
parent = import_module("dossiers.E-211-outdoor-heat-mitigation-and-usable-public-space.acceptance")


@dataclass(frozen=True)
class ExposureBounds:
    original_weather_qualified_site_dates: frozenset
    paired_positions_and_frozen_weights_independently_verified: bool
    null_complete_and_adverse_results_reported: bool
    improved_wbgt_lower: Fraction
    incremental_mist_wbgt_lower: Fraction
    exposed_original_high_share: Fraction
    relative_high_exposure_drop_lower: Fraction
    adverse_improved_wbgt_lower: Fraction | None
    adverse_incremental_wbgt_lower: Fraction | None
    adverse_relative_high_exposure_drop_lower: Fraction | None
    exposed_outdoor_visitor_minutes_per_original_hour: Fraction
    outdoor_visitor_minute_retention_lower: Fraction
    accessible_refuge_and_queue_capacity_verified: bool
    original_access_tail_drop_lower: Fraction | None = None
    worker_burden_reduction_lower: Fraction | None = None
    original_paid_shifts_and_protections_verified: bool = False

    def thermal(self, mist):
        if not (self.paired_positions_and_frozen_weights_independently_verified
                and self.null_complete_and_adverse_results_reported
                and self.adverse_improved_wbgt_lower is not None
                and self.adverse_relative_high_exposure_drop_lower is not None):
            return False
        return (min(self.improved_wbgt_lower,self.adverse_improved_wbgt_lower)>=Fraction(3,2)
                and Fraction(15,100)<=self.exposed_original_high_share<=1
                and min(self.relative_high_exposure_drop_lower,self.adverse_relative_high_exposure_drop_lower)>=Fraction(3,10)
                and (not mist or (self.adverse_incremental_wbgt_lower is not None
                     and min(self.incremental_mist_wbgt_lower,self.adverse_incremental_wbgt_lower)>=Fraction(1,2))))

    def observed(self):
        return (self.exposed_outdoor_visitor_minutes_per_original_hour>=10
                and self.outdoor_visitor_minute_retention_lower>=Fraction(95,100)
                and self.accessible_refuge_and_queue_capacity_verified)


@dataclass(frozen=True)
class Operations:
    market: str
    site: str
    year: int
    verified_open_qualifying_hours: Fraction
    signed_ordinary_service_and_frozen_capacity: bool


def score(days, *, original_calendar, original_roster, thermal_contrasts, exposure, service,
          fixed_days=None, fixed_exposure=None, fixed_service=None):
    days=list(days)
    markets,years=parent.MARKETS,parent.YEARS
    keys={(m,y) for m in markets for y in years}
    sites={(m,s,y) for m,roster in original_roster.items() for s in roster for y in years}
    if set(original_roster)!=markets or sum(map(len,original_roster.values()))!=len(set().union(*original_roster.values())):
        raise ValueError("Freeze the original disjoint market site rosters.")

    def venue_totals(rows):
        dates={(d.market,d.site,d.day) for d in rows}
        if (len(dates)!=len(rows) or dates!=original_calendar
                or any((d.market,d.site,d.day.year) not in sites for d in rows)):
            raise ValueError("The comparison must retain every original site-day.")
        hot=[d for d in rows if d.qualifies()]
        original=dict.fromkeys(sites,Fraction(0))
        closed=dict.fromkeys(sites,Fraction(0))
        site_days={(m,y):set() for m,y in keys}
        for d in hot:
            key=d.market,d.site,d.day.year
            original[key]+=d.scheduled_eligible_hours
            closed[key]+=d.scheduled_eligible_hours if d.closed else 0
            site_days[d.market,d.day.year].add((d.site,d.day))
        return original,closed,site_days

    def complete_exposure(comparisons, site_days, mist):
        if comparisons.keys()!=keys:
            return False
        for (m,y),r in comparisons.items():
            dates=site_days[m,y]
            if (len(original_roster[m])<3 or any(sum(s==q for s,_ in dates)<10 for q in original_roster[m])
                    or r.original_weather_qualified_site_dates!=dates or not r.thermal(mist)):
                return False
        return True

    def observed(comparisons, operations, totals, closed):
        entries=list(operations)
        by_site={(p.market,p.site,p.year):p for p in entries}
        if not by_site.keys()<=sites or len(by_site)!=len(entries):
            raise ValueError("Retain separate evidence per original site-year.")
        for k,o in by_site.items():
            if not 0<=o.verified_open_qualifying_hours<=totals[k]-closed[k]:
                raise ValueError("Closed hours cannot count as service.")
        return (set(by_site)==sites and all(o.signed_ordinary_service_and_frozen_capacity
                and o.verified_open_qualifying_hours>=totals[k]*Fraction(4,5) for k,o in by_site.items())
                and all(r.observed() for r in comparisons.values()))

    total,closed,dates=venue_totals(days)
    controls=parent.controls(days,original_roster,thermal_contrasts,False)
    parent_mist=bool(controls and all(c.mist() for c in controls))
    thermal=parent_mist and complete_exposure(exposure,dates,True)
    ordinary=thermal and observed(exposure,service,total,closed)

    fixed=False
    if fixed_days is not None and fixed_exposure is not None and fixed_service is not None:
        fixed_total,fixed_closed,fixed_dates=venue_totals(list(fixed_days))
        fixed=(fixed_total==total and fixed_dates==dates and complete_exposure(fixed_exposure,fixed_dates,False)
               and observed(fixed_exposure,fixed_service,fixed_total,fixed_closed))
    return dict(parent_shade_and_mist=parent_mist,thermal_and_burden=thermal,ordinary_recurring=ordinary,
                worker_extension=ordinary and all(r.original_paid_shifts_and_protections_verified
                    and r.worker_burden_reduction_lower is not None and r.worker_burden_reduction_lower>=Fraction(1,4)
                    for r in exposure.values()),
                upper_exposure_extension=ordinary and all(r.original_access_tail_drop_lower is not None
                    and r.original_access_tail_drop_lower>=1 for r in exposure.values()),
                ordered_fixed=not ordinary and fixed)
