"""Verify loaded authorized aircraft, matched neighborhood noise and actual fare coverage."""

from dataclasses import dataclass
from itertools import product

PHASES=("arrival","departure","cruise")
CLASSES=("pad_boundary","corridor")
POWERTRAINS=("battery","hybrid","fuel_cell","conventional")


@dataclass(frozen=True)
class Acoustic:
    phase: str
    receptor: str
    site_pair_counts: tuple[tuple[str,int],...]
    lower_max_reduction_db: float
    lower_exposure_reduction_db: float
    comparable_ordinary_helicopter_and_environment: bool
    independently_clustered_and_synchronized: bool

    def passes(self):
        sites=dict(self.site_pair_counts)
        return (len(sites)==len(self.site_pair_counts) and len(sites)>=2 and min(sites.values())>=10
                and sum(sites.values())>=30 and min(self.lower_max_reduction_db,self.lower_exposure_reduction_db)>=5
                and self.comparable_ordinary_helicopter_and_environment and self.independently_clustered_and_synchronized)


@dataclass(frozen=True)
class Leg:
    identifier: str
    aircraft: str
    origin: str
    destination: str
    miles: float
    completed_occupied_paid_domestic: bool
    no_assigned_pilot_aboard: bool
    onboard_tactical: bool
    ordinary_open_unaffiliated_bookable: bool
    own_route_version_and_authority: bool

    def qualifies(self,crew):
        return (self.completed_occupied_paid_domestic and self.ordinary_open_unaffiliated_bookable
                and self.own_route_version_and_authority and self.origin!=self.destination and 10<=self.miles<=60
                and (crew=="allowed" or self.no_assigned_pilot_aboard)
                and (crew!="onboard" or self.onboard_tactical))


@dataclass(frozen=True)
class Program:
    powertrain: str
    approval_and_record_version_matched: bool
    independently_traced_all_phase_sources: bool
    lawful_technical_test_by_deadline: bool
    seats_for_passengers: int
    approved_test_kg_passengers_bags: float
    crew_and_operational_mass_separately_verified: bool
    reserve_and_late_power_validated: bool
    actual_returns_recovery_and_original_shocks_registered: bool
    verified_two_nonoverlapping_30day_service_blocks: bool
    acoustics: tuple[Acoustic,...]
    completed_ledger: tuple[Leg,...]
    lower_independent_unaffiliated_fares: float
    upper_independent_full_cost: float
    complete_same_service_twelve_month_cost_and_funding_audit: bool

    def technical(self):
        required=set(product(PHASES,CLASSES))
        return (self.powertrain in POWERTRAINS and self.approval_and_record_version_matched
                and self.independently_traced_all_phase_sources and self.lawful_technical_test_by_deadline
                and self.seats_for_passengers>=4 and self.approved_test_kg_passengers_bags>=400
                and self.crew_and_operational_mass_separately_verified and self.reserve_and_late_power_validated
                and required<={(a.phase,a.receptor) for a in self.acoustics}
                and all(a.passes() for a in self.acoustics))

    def routine(self,crew):
        if not (self.technical() and self.verified_two_nonoverlapping_30day_service_blocks
                and self.actual_returns_recovery_and_original_shocks_registered
                and self.complete_same_service_twelve_month_cost_and_funding_audit
                and self.lower_independent_unaffiliated_fares>=self.upper_independent_full_cost>0):
            return False
        legs=tuple(leg for leg in self.completed_ledger if leg.qualifies(crew))
        if (len(legs)<1000 or len({v.identifier for v in self.completed_ledger})!=len(self.completed_ledger)
                or len({v.aircraft for v in legs})<2):
            return False
        pairs={}
        for leg in legs:
            pair=tuple(sorted((leg.origin,leg.destination)))
            pairs[pair]=pairs.get(pair,0)+1
        used_pairs=[p for p,n in pairs.items() if n>=100]
        return len(used_pairs)>=2 and len({s for p in used_pairs for s in p})>=3
