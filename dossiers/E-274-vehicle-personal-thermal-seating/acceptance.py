"""Score measured transportation seat output across road, scheduled flight and orbit."""

from dataclasses import dataclass
from datetime import date

CUTOFF=date(2036,12,31)
MODES=("warm","cool")


@dataclass(frozen=True)
class Physical:
    warm_lower_w: float
    cool_lower_w: float
    independent_same_seat_reference_and_20min: bool
    authorized_phase_posture_and_safe_fallback: bool
    available_independent_seat_choice: bool
    seat_delivers_direct_output: bool
    cold_below_cabin: float = 0
    verified_local_refrigeration: bool = False
    adjacent_shift_upper_w: float = 10

    def passes(self,route="seat"):
        return (min(self.warm_lower_w,self.cool_lower_w)>=10
                and self.independent_same_seat_reference_and_20min
                and self.authorized_phase_posture_and_safe_fallback and self.available_independent_seat_choice
                and (self.seat_delivers_direct_output if route=="seat" else not self.seat_delivers_direct_output))

    def refrigerated(self):
        return self.passes() and self.verified_local_refrigeration and self.cold_below_cabin>=2


@dataclass(frozen=True)
class Road:
    active_new_share_lower: float
    registered_stock_share_lower: float
    audited_occupant_sessions_30_minutes: int
    independent_auto_groups: int
    two_independently_operated_valid_positions: bool
    verified_original_scope_occupancy_weather_and_vehicle_identity: bool
    physical: Physical
    privately_portable_two_products: bool = False

    def passes(self,route="seat"):
        return (self.active_new_share_lower>=.20 and self.registered_stock_share_lower>=.10
                and self.audited_occupant_sessions_30_minutes>=100 and self.independent_auto_groups>=2
                and self.two_independently_operated_valid_positions
                and self.verified_original_scope_occupancy_weather_and_vehicle_identity
                and self.physical.passes(route))


@dataclass(frozen=True)
class Carrier:
    operator: str
    ultimate_control_group: str
    paid_distinct_segment_ids: frozenset[str]
    mode_opportunities: tuple[int,int]
    mode_successes: tuple[int,int]
    ordinary_scheduled_us_link_with_approved_installation: bool
    dual_occupied_neighbors_verified: bool
    physical: Physical
    privately_portable_two_products: bool = False

    def passes(self,track):
        return (self.ordinary_scheduled_us_link_with_approved_installation and len(self.paid_distinct_segment_ids)>=250
                and min(self.mode_opportunities)>=25
                and all(.9*n<=k<=n for n,k in zip(self.mode_opportunities,self.mode_successes))
                and self.physical.passes()
                and (track!="cold" or self.physical.refrigerated())
                and (track!="paired" or self.dual_occupied_neighbors_verified and self.physical.adjacent_shift_upper_w<=3)
                and (track!="recall" or self.privately_portable_two_products))


def scheduled(carriers,track="main"):
    chosen=tuple(c for c in carriers if c.passes(track))
    return len({c.ultimate_control_group for c in chosen})>=2 and len(set().union(
        *(c.paid_distinct_segment_ids for c in chosen)))>=1000


@dataclass(frozen=True)
class SpaceUse:
    account: str
    seat: str
    mode: str
    independent_record: bool
    reclined_or_supine: bool
    succeeded: bool
    noncrew_paid: bool = True


@dataclass(frozen=True)
class Flight:
    voyage: str
    operator: str
    launched_date: date
    full_revolution_and_completed: bool
    operator_approval_and_actual_cabin_records: bool
    uses: tuple[SpaceUse,...]
    physical: Physical
    private_profile_and_physical_scope: bool = False
    independent_seat_product: str = ""


def orbital(flights,require_portable=False):
    eligible=tuple(f for f in flights if date(2035,1,1)<=f.launched_date<=CUTOFF
                   and f.full_revolution_and_completed and f.operator_approval_and_actual_cabin_records
                   and f.physical.passes())
    if len({f.voyage for f in eligible})<3 or len({f.voyage for f in eligible})!=len(eligible):
        return False
    if any(not any(u.noncrew_paid and u.independent_record and u.succeeded for u in f.uses) for f in eligible):
        return False
    rows=tuple((f.voyage,u) for f in eligible for u in f.uses if u.noncrew_paid)
    if len({(voyage,u.account) for voyage,u in rows})!=len(rows) or len(rows)<8 or len({u.account for _,u in rows})<2:
        return False
    for mode in MODES:
        original=tuple(u for _,u in rows if u.mode==mode)
        good=tuple(u for u in original if u.succeeded and u.independent_record)
        if not original or len(good)<len(original)*.9 or not any(u.reclined_or_supine for u in good):
            return False
    return (not require_portable or (all(f.private_profile_and_physical_scope for f in eligible)
                    and (len({f.operator for f in eligible})>=2
                         or len({f.independent_seat_product for f in eligible if f.independent_seat_product})>=2)))
