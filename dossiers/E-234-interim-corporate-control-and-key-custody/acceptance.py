"""Independent attestations for acting office, operational delegation and protected custody."""

from dataclasses import dataclass
from datetime import date, datetime

CUTOFF = date(2036, 9, 30)


@dataclass(frozen=True)
class Case:
    us_revenue_2026: float
    delaware_and_substantial_us_operations: bool
    independently_verified_ai_decision_units: int
    ordinary_ai_operating_days_before_event: int
    authorized_adoption: date
    first_confirmed_qualifying_trigger: datetime
    effective_usable_scope_time: datetime
    evidence_end: datetime
    standing_confers_authority: bool
    confirmed_governing_authority_and_first_event: bool
    independent_witnessed_material_classes: tuple[str, ...]
    lawful_early_end_after_ordinary_acts: bool
    unchanged_primary_custody_attested: bool
    unilateral_primary_signing_or_policy_change: bool
    public_corroboration: bool

    def qualifies(self, *, standing=True, wider=False, public=False):
        years = range(2029, 2034) if wider else (2031,)
        chronology = (0 <= (self.effective_usable_scope_time - self.first_confirmed_qualifying_trigger).total_seconds() <= 72 * 3600
                      and self.effective_usable_scope_time <= self.evidence_end and self.evidence_end.date() <= CUTOFF)
        grant = (self.standing_confers_authority and self.authorized_adoption.year in years
                 and self.authorized_adoption < self.first_confirmed_qualifying_trigger.date()) if standing else (
                     not self.standing_confers_authority and self.first_confirmed_qualifying_trigger.date()
                     <= self.authorized_adoption <= self.effective_usable_scope_time.date())
        return (self.delaware_and_substantial_us_operations and self.us_revenue_2026 >= 100_000_000
                and self.independently_verified_ai_decision_units >= 2 and self.ordinary_ai_operating_days_before_event >= 90
                and self.confirmed_governing_authority_and_first_event and grant and chronology
                and len(set(self.independent_witnessed_material_classes)) >= 2
                and ((self.evidence_end - self.effective_usable_scope_time).days >= 7 or self.lawful_early_end_after_ordinary_acts)
                and self.unchanged_primary_custody_attested and not self.unilateral_primary_signing_or_policy_change
                and (not public or self.public_corroboration))
