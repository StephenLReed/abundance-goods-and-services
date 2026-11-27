"""Audit original upkeep duty, physical readiness and distinct labor and reach extensions."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

CORE = frozenset({"clay", "golf", "ski", "ice", "trail", "pool"})
FULL = CORE | {"grass"}


@dataclass(frozen=True)
class SiteWindow:
    family: str
    operator: str
    site: str
    block: int
    first_scheduled_day: date
    last_scheduled_day: date
    at_least_four_active_weeks: bool
    public_admission_verified: bool
    total_required_price_usd: Fraction
    comparable_local_q75_price_usd: Fraction | None
    independent_paid_staffing_or_contract_and_permitted: bool

    def qualifies(self):
        public_price = self.total_required_price_usd==0 or (
            self.comparable_local_q75_price_usd is not None
            and 0<self.total_required_price_usd<=self.comparable_local_q75_price_usd)
        return (self.public_admission_verified and public_price
                and self.independent_paid_staffing_or_contract_and_permitted
                and self.first_scheduled_day.year==self.last_scheduled_day.year==2036
                and self.last_scheduled_day-self.first_scheduled_day>=timedelta(days=27)
                and self.at_least_four_active_weeks)


@dataclass(frozen=True)
class OriginalWork:
    original_id: str
    family: str
    operator: str
    site: str
    block: int
    original_frozen_staffed_work_minutes: Fraction
    accepted_end_state_before_required_reopening: bool
    actual_certified_powered_standard_minutes: Fraction
    actual_certified_unattended_standard_minutes: Fraction

    def credits(self):
        weight=self.original_frozen_staffed_work_minutes
        powered=self.actual_certified_powered_standard_minutes
        unattended=self.actual_certified_unattended_standard_minutes
        if weight<=0 or not 0<=unattended<=powered<=weight:
            raise ValueError("Use nonnegative independently measured standard-minute credits capped by original weight.")
        return (weight,powered,unattended) if self.accepted_end_state_before_required_reopening else (weight,0,0)


@dataclass(frozen=True)
class LaborAudit:
    family: str
    independently_matched_current_best_and_equal_accepted_quality: bool
    original_frame_verified: bool
    reference_hours_per_original: Fraction
    technology_hours_per_original: Fraction
    reference_direct_real_cost_per_original: Fraction
    technology_direct_real_cost_per_original: Fraction

    def passes(self):
        return (self.independently_matched_current_best_and_equal_accepted_quality and self.original_frame_verified
                and self.reference_hours_per_original>0 and self.reference_direct_real_cost_per_original>0
                and 0<=self.technology_hours_per_original<=self.reference_hours_per_original/5
                and 0<=self.technology_direct_real_cost_per_original<=self.reference_direct_real_cost_per_original/5)


@dataclass(frozen=True)
class ReachAudit:
    family: str
    frozen_representative_eligible_site_frame: bool
    independently_validated_access_share: Fraction


@dataclass(frozen=True)
class ClayEvent:
    original_event_id: str
    clay_site: str
    block: int
    event_duration_hours: Fraction
    playing_footprint_share: Fraction
    protection_and_load_in_scope: bool
    elapsed_to_match_readiness_hours: Fraction | None
    opened_ready_before_scheduled_play: bool

    def qualifies(self):
        return (self.event_duration_hours>=4 and Fraction(1,2)<=self.playing_footprint_share<=1
                and self.protection_and_load_in_scope and self.elapsed_to_match_readiness_hours is not None
                and 0<=self.elapsed_to_match_readiness_hours<=12 and self.opened_ready_before_scheduled_play)


def _acceptance(rows):
    return bool(rows) and sum(r.accepted_end_state_before_required_reopening for r in rows)*10>=len(rows)*9


def assess_family(windows, rows, expected_counts):
    keys={(r.operator,r.site,r.block) for r in windows}
    roster={(r.operator,r.site) for r in windows}
    sites={r.site for r in windows}
    operators={r.operator for r in windows}
    counts=Counter((r.operator,r.site,r.block) for r in rows)
    if (len(keys)!=len(windows) or len(sites)!=len(roster) or any(k[2] not in (1,2) for k in keys)
            or set(counts)-keys):
        raise ValueError("Reconcile original sites and operator blocks.")
    balanced = keys == {(o,s,b) for o,s in roster for b in (1,2)}
    original = bool(expected_counts) and counts==expected_counts
    readiness = (balanced and len(sites)>=20 and len(operators)>=2 and original and set(counts)==keys
                 and all(sum(o==op for o,_ in roster)>=6 for op in operators) and all(w.qualifies() for w in windows))
    if not readiness:
        return False, False, sites
    periods = {(r.operator,r.site,r.block):r for r in windows}
    if any(periods[o,s,1].last_scheduled_day >= periods[o,s,2].first_scheduled_day for o,s in roster):
        return False, False, sites
    weighted = {b:[r.credits() for r in rows if r.block==b] for b in (1,2)}
    for period, work in weighted.items():
        original_minutes = sum(t[0] for t in work)
        if len(work)<120 or sum(t[1] for t in work)*2<original_minutes:
            return False, False, sites
        season = [r for r in rows if r.block==period]
        if not _acceptance(season):
            return False, False, sites
        for operator in operators:
            if not _acceptance([r for r in season if r.operator==operator]):
                return False,False,sites
        for operator,site in roster:
            sample = [r for r in season if (r.operator,r.site)==(operator,site)]
            if len(sample)<8 or not _acceptance(sample):
                return False,False,sites
    autonomous = all(sum(t[2] for t in work)*10 >= sum(t[0] for t in work)*9 for work in weighted.values())
    return True,autonomous,sites


def evaluate(windows, opportunities, *, frozen_original_counts, independently_certified_specs_and_ready_conditions,
             declaration_and_identity_verified, independent_reach=(), workforce=(), original_events=(),
             independent_event_scope_and_original_logs=False, independent_spectator_clay_share=None,
             matched_focused_staffed_families=()):
    site_windows,rows=list(windows),list(opportunities)
    workforce=list(workforce)
    reach=list(independent_reach)
    events=list(original_events)
    if (len({r.original_id for r in rows})!=len(rows) or any(not r.original_id for r in rows)
            or any(r.family not in FULL for r in site_windows+rows+workforce+reach)
            or len({r.family for r in workforce})!=len(workforce)
            or len({r.family for r in reach})!=len(reach)
            or len({e.original_event_id for e in events})!=len(events)):
        raise ValueError("Reconcile the original work, surface, event and extension ledgers.")
    outcomes = {f:assess_family([r for r in site_windows if r.family==f],[r for r in rows if r.family==f],
                                frozen_original_counts.get(f,{})) for f in sorted(FULL)}
    permitted = set(independently_certified_specs_and_ready_conditions)
    families = {f:bool(declaration_and_identity_verified and f in permitted and x[0]) for f,x in outcomes.items()}
    six = all(families[f] for f in CORE)
    seven = six and families["grass"]
    expanded = (seven and {r.family for r in reach}==FULL
                and all(r.frozen_representative_eligible_site_frame
                        and Fraction(1,10)<=r.independently_validated_access_share<=1 for r in reach))
    labor = seven and {r.family for r in workforce}==FULL and all(r.passes() for r in workforce)
    autonomy = seven and all(x[1] for x in outcomes.values())
    clay_recovery = (families["clay"] and independent_event_scope_and_original_logs and bool(events)
                     and all(e.block in (1,2) and e.clay_site in outcomes["clay"][2] for e in events)
                     and all(sum(e.block==b for e in events)>=20
                             and len({e.clay_site for e in events if e.block==b})>=2
                             and sum(e.block==b and e.qualifies() for e in events)*10
                             >=9*sum(e.block==b for e in events) for b in (1,2)))
    spectator = families["clay"] and independent_spectator_clay_share is not None and Fraction(9,10)<=independent_spectator_clay_share<=1
    return dict(families=families,six_clay=six,full_seven=seven,expanded_ten_percent=expanded,
                independent_near_zero_labor=labor,unattended_workload=autonomy,qualified_clay_event_recovery=clay_recovery,
                representative_spectator_clay=spectator,
                ordered_staffed_upgrade=declaration_and_identity_verified and not seven and len(CORE & set(matched_focused_staffed_families))>=3)
