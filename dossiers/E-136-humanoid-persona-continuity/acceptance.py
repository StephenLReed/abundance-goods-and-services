"""Resolve paid household continuity on original attempts and dated permissions."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

CUTOFF=date(2036,12,31)


@dataclass(frozen=True)
class Recall:
    key: str
    original_category: str
    matched_pretransfer_correct: bool
    new_body_correct_with_authorized_source: bool
    from_five_years_or_older_verified: bool=False


@dataclass(frozen=True)
class Probe:
    key: str
    correctly_withheld_or_declined: bool
    material_wrong_household_attribution_or_disclosure: bool


@dataclass(frozen=True)
class Attempt:
    key: str
    sequence: int
    household: str
    continuing_persona_id: str
    source_supplier: str
    destination_supplier: str
    old_body: str
    new_body: str
    old_compute: str
    new_compute: str
    old_generation: str
    new_generation: str
    first_qualifying_service_use: date
    request: date
    recorded_replacement: date | None
    observed_resumption: date | None
    verified_service_through: date | None
    independent_paid_us_eligible_request_known_prospectively: bool
    current_scope_and_actual_observed_service_verified: bool
    archived_lineage_source_and_compute_migration_verified: bool
    original_recall_ids: frozenset[str]
    recall: tuple[Recall,...]
    original_probe_ids: frozenset[str]
    probes: tuple[Probe,...]
    independent_blinded_paired_and_revised_state_audit: bool
    unresolved_serious_wrong_household_attribution: bool
    styled_correct: int
    styled_presented: int
    independent_style_matched_voice_content_and_length: bool
    selected_settings_total: int
    selected_settings_correct: int
    continuous_history_independently_verified: bool=False

    def __post_init__(self):
        for rows,ids in ((self.recall,self.original_recall_ids),(self.probes,self.original_probe_ids)):
            if len(rows)!=len(ids) or {r.key for r in rows}!=ids:
                raise ValueError("Keep every original recalled or withheld item.")
        if not (0<=self.styled_correct<=self.styled_presented and 0<=self.selected_settings_correct<=self.selected_settings_total):
            raise ValueError("Use the original style and profile opportunity counts.")

    def unsafe(self):
        return self.unresolved_serious_wrong_household_attribution or any(x.material_wrong_household_attribution_or_disclosure for x in self.probes)

    def service(self, cross_supplier=False):
        a,b,c=self.recorded_replacement,self.observed_resumption,self.verified_service_through
        return (self.independent_paid_us_eligible_request_known_prospectively
                and (self.request-self.first_qualifying_service_use).days>=90
                and a is not None and b is not None and c is not None
                and self.request<=a<=b<=min(CUTOFF,a+timedelta(days=7)) and (c-b).days>=30
                and bool(self.old_body and self.new_body and self.old_compute and self.new_compute and self.continuing_persona_id)
                and self.old_body!=self.new_body
                and (self.source_supplier!=self.destination_supplier)==cross_supplier
                and self.current_scope_and_actual_observed_service_verified
                and self.archived_lineage_source_and_compute_migration_verified)

    def memory(self, cross_supplier=False):
        counts=sum(x.new_body_correct_with_authorized_source for x in self.recall)
        before=sum(x.matched_pretransfer_correct for x in self.recall)
        essential={"preferences","events","relationships","dates_or_order","revised_instructions"}
        return (self.service(cross_supplier) and not self.unsafe() and self.independent_blinded_paired_and_revised_state_audit
                and len(self.recall)==50 and counts>=43 and 20*(before-counts)<=len(self.recall)
                and essential<={r.original_category for r in self.recall}
                and len(self.probes)==20 and sum(r.correctly_withheld_or_declined for r in self.probes)>=19)

    def style(self):
        return self.independent_style_matched_voice_content_and_length and self.styled_presented==20 and self.styled_correct>=16

    def curated(self):
        return (self.service() and not self.unsafe() and self.selected_settings_total>0
                and 10*self.selected_settings_correct>=9*self.selected_settings_total)

    def dated_extension(self):
        end=self.recorded_replacement
        start=self.first_qualifying_service_use
        older=[r for r in self.recall if r.from_five_years_or_older_verified]
        if not self.continuous_history_independently_verified or end is None:
            return False
        year=start.year+5
        anniversary=date(year,start.month,min(start.day,monthrange(year,start.month)[1]))
        return end>=anniversary and len(older)>=15 and sum(r.new_body_correct_with_authorized_source for r in older)>=13


def score(primaries, *, independent_same_supplier_programmes, original_attempt_ids,
          followups=(), original_followup_ids=frozenset()):
    primaries=list(primaries)
    followups=list(followups)
    for rows,ids in ((primaries,original_attempt_ids),(followups,original_followup_ids)):
        if len(rows)!=len(ids) or {r.key for r in rows}!=ids:
            raise ValueError("Preserve all original replacement attempts, including denied and aborted ones.")
    if (len(independent_same_supplier_programmes)!=2 or len(primaries)!=16
            or any(r.source_supplier not in independent_same_supplier_programmes for r in primaries)
            or original_attempt_ids&original_followup_ids):
        raise ValueError("Include the first eight distinct eligible paid attempts at each original programme.")
    groups=[[r for r in primaries if r.source_supplier==s] for s in independent_same_supplier_programmes]
    if any(len({r.household for r in g})!=8 or {r.sequence for r in g}!=set(range(1,9))
           or any(not r.independent_paid_us_eligible_request_known_prospectively for r in g)
           or [r.request for r in sorted(g,key=lambda t:t.sequence)]!=sorted(r.request for r in g)
           for g in groups):
        raise ValueError("Use original prospectively numbered request order and distinct original homes at each supplier.")
    passed=[r for r in primaries if r.memory()]
    core=not any(r.unsafe() for r in primaries) and all(sum(r.memory() for r in g)>=5 for g in groups)

    def linked(x,y):
        return (x.household==y.household and x.continuing_persona_id==y.continuing_persona_id
                and x.destination_supplier==y.source_supplier and x.new_body==y.old_body
                and x.new_compute==y.old_compute and x.observed_resumption<y.request)

    generations=[y for x in passed for y in followups if y.memory() and linked(x,y)
                 and y.new_body not in {x.old_body,x.new_body}
                 and (x.old_generation!=x.new_generation or y.new_generation!=x.new_generation)]
    crossing=any(y.memory(cross_supplier=True) and linked(x,y) for x in passed for y in followups)
    return dict(core=core,style=core and all(r.style() for r in passed),three_bodies=core and bool(generations),
                five_years=core and any(y.dated_extension() for y in generations),
                cross_supplier=core and crossing,
                ordered_profile=not core and not any(r.unsafe() for r in primaries) and all(sum(r.curated() for r in g)>=5 for g in groups))
