"""Independently score observed setup, guest-owned transfer and scoped expiry."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction
from itertools import combinations

QUARTERS={2,4}
CHALLENGES={"room_change","offline","revocation","turnover"}


@dataclass(frozen=True)
class Stay:
    key: str
    property: str
    guest: str
    nights: int
    intake_original: datetime
    setup_deadline: datetime
    first_permitted_entry_in_agreed_window: datetime | None
    verified_actual_entry: datetime | None
    observed_ready_time: datetime | None
    final_authorized_room: str
    audited_ready_room: str | None
    measured_zone_error_c: Fraction
    verified_named_scene_or_relative_lux_error: Fraction | None
    complete_authorized_temperature_light_stock: bool
    preset_record_items_and_no_unapproved_substitutions_verified: bool
    occupied_fifteen_minutes_or_voluntary_change_verified: bool
    refused_or_delay_manipulated_authorized_entry: bool
    paid_adult_lead_accepted: bool
    active_staff_minutes: Fraction
    physical_placement_and_control_substantially_automatic: bool
    same_guest_owned_selected_profile: str | None
    guest_controlled_authorized_direct_reuse_without_rebuild: bool
    two_independent_authorized_furniture_zones_pass: bool=False
    both_fit_and_opposing_measured_net_thermal_transfer: bool=False
    contact_grant_end_seconds: Fraction | None=None
    scoped_contact_preferences_deleted_and_no_replay: bool=False

    def setup(self):
        deadline=self.setup_deadline
        if self.first_permitted_entry_in_agreed_window is not None:
            deadline=min(self.first_permitted_entry_in_agreed_window,deadline)
        return (1<=self.nights<=7 and self.paid_adult_lead_accepted
                and self.observed_ready_time is not None and self.verified_actual_entry is not None
                and self.observed_ready_time<=min(deadline,self.verified_actual_entry)
                and bool(self.final_authorized_room) and self.audited_ready_room==self.final_authorized_room
                and abs(self.measured_zone_error_c)<=1
                and self.verified_named_scene_or_relative_lux_error is not None
                and abs(self.verified_named_scene_or_relative_lux_error)<=Fraction(1,5)
                and self.complete_authorized_temperature_light_stock
                and self.preset_record_items_and_no_unapproved_substitutions_verified
                and self.occupied_fifteen_minutes_or_voluntary_change_verified
                and not self.refused_or_delay_manipulated_authorized_entry)

    def automatic(self):
        return (self.setup() and 0<=self.active_staff_minutes<=5
                and self.physical_placement_and_control_substantially_automatic)

    def portable(self):
        return self.setup() and bool(self.same_guest_owned_selected_profile) and self.guest_controlled_authorized_direct_reuse_without_rebuild

    def furniture(self):
        return self.portable() and self.two_independent_authorized_furniture_zones_pass

    def contact(self):
        return (self.furniture() and self.both_fit_and_opposing_measured_net_thermal_transfer
                and self.contact_grant_end_seconds is not None and 0<=self.contact_grant_end_seconds<=10
                and self.scoped_contact_preferences_deleted_and_no_replay)


@dataclass(frozen=True)
class Lifecycle:
    key: str
    room: str
    challenge: str
    immediate_grant_isolation_at_first_expiry_checkout_or_revocation: bool
    neutral_reset_before_next_occupancy: bool
    processor_operational_and_credential_copies_unavailable_within_24h: bool
    no_replay_from_backup_and_expiry_within_30d: bool
    restore_and_legitimate_retained_logs_do_not_recreate_prior_profile: bool
    no_unauthorized_read_or_carryover: bool
    eligible_stay_can_continue_without_prior_profile: bool

    def passes(self):
        return all((self.immediate_grant_isolation_at_first_expiry_checkout_or_revocation,
                    self.neutral_reset_before_next_occupancy,self.processor_operational_and_credential_copies_unavailable_within_24h,
                    self.no_replay_from_backup_and_expiry_within_30d,self.restore_and_legitimate_retained_logs_do_not_recreate_prior_profile,
                    self.no_unauthorized_read_or_carryover,self.eligible_stay_can_continue_without_prior_profile))


@dataclass(frozen=True)
class Trial:
    operator: str
    quarter: int
    original_audited_stays: frozenset[str]
    audited_stays: tuple[Stay,...]
    paired_use_frame: tuple[Stay,...]
    paired_use_original_ids: frozenset[str]
    required_properties: frozenset[str]
    ordinary_properties: frozenset[str]
    rental_properties: frozenset[str]
    original_challenges: frozenset[str]
    lifecycle: tuple[Lifecycle,...]
    independent_scope_and_instrumentation_qualified: bool

    def validate(self):
        for rows,keys in ((self.audited_stays,self.original_audited_stays),(self.paired_use_frame,self.paired_use_original_ids),
                          (self.lifecycle,self.original_challenges)):
            if len(rows)!=len(keys) or {x.key for x in rows}!=keys:
                raise ValueError("Keep all original stays or challenges, including refused and failed cases.")
        if any(x.intake_original.year!=2036 or (x.intake_original.month-1)//3+1!=self.quarter
               or x.property not in self.required_properties for x in (*self.audited_stays,*self.paired_use_frame)):
            raise ValueError("Retain original assigned operator-quarter property obligations.")
        if not (self.ordinary_properties|self.rental_properties)<=self.required_properties:
            raise ValueError("Property type must refer to the original independently qualified property frame.")
        by={x.key:x for x in self.audited_stays}
        if any(x.key in by and by[x.key]!=x for x in self.paired_use_frame):
            raise ValueError("The same original stay must agree in audit and portability evidence.")

    def exposure(self,fn):
        groups=([x for x in self.audited_stays if x.property==p] for p in self.required_properties)
        return (self.independent_scope_and_instrumentation_qualified and len(self.audited_stays)>=200
                and len(self.required_properties)>=2 and bool(self.ordinary_properties&self.required_properties)
                and all(len(g)>=50 and 10*sum(fn(x) for x in g)>=9*len(g) for g in groups))

    def forgetting(self):
        return (len(self.lifecycle)>=200 and len({x.room for x in self.lifecycle})>=25
                and CHALLENGES<={x.challenge for x in self.lifecycle} and all(x.passes() for x in self.lifecycle))


def score(trials, *, independent_paid_us_operators, original_audit_verified):
    trials=list(trials)
    expected={(p,q) for p in independent_paid_us_operators for q in QUARTERS}
    by={(t.operator,t.quarter):t for t in trials}
    if len(independent_paid_us_operators)!=2 or set(by)!=expected or len(by)!=len(trials):
        raise ValueError("Use the frozen two independent U.S. operators in both original quarters.")
    for t in trials:
        t.validate()
    one,two=sorted(independent_paid_us_operators)

    def audit(fn):
        if not original_audit_verified or not all(t.exposure(fn) for t in trials):
            return False
        for q in QUARTERS:
            both=[by[one,q],by[two,q]]
            if len(both[0].required_properties|both[1].required_properties)<4:
                return False
            guest_sets=[{x.guest for x in (*t.audited_stays,*t.paired_use_frame) if fn(x)} for t in both]
            if min(map(len,guest_sets))<100 or len(set.union(*guest_sets))<1000:
                return False
        return True

    def paired(fn, property_class=None):
        for q in QUARTERS:
            groups={}
            for op in (one,two):
                t=by[op,q]
                for s in t.paired_use_frame:
                    type_matches=(property_class is None or (s.property in t.rental_properties)==(property_class=="rental"))
                    if fn(s) and type_matches:
                        groups.setdefault(s.guest,[]).append((op,s))
            counted=set()
            directions={one:set(),two:set()}
            for guest,stays in groups.items():
                for (a,x),(b,y) in combinations(stays,2):
                    if (a==b or x.same_guest_owned_selected_profile!=y.same_guest_owned_selected_profile
                            or x.verified_actual_entry==y.verified_actual_entry):
                        continue
                    directions[a if x.verified_actual_entry<y.verified_actual_entry else b].add(guest)
                    counted.add(guest)
            if len(counted)<1000 or min(map(len,directions.values()))<100:
                return False
        return True

    basic=audit(Stay.setup)
    portability=basic and audit(Stay.portable) and paired(Stay.portable)
    private=portability and all(t.forgetting() for t in trials)
    duo=private and audit(Stay.furniture) and paired(Stay.furniture)
    return dict(physical_setup=basic,substantial_automation=basic and audit(Stay.automatic),portability=portability,
                portability_with_forgetting=private,independent_furniture_zones=duo,
                opposing_modes_contact_end=duo and audit(Stay.contact) and paired(Stay.contact),
                independently_qualified_rentals=private and paired(Stay.portable,"rental") and paired(Stay.portable,"hotel"))
