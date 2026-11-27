"""Score loaded service, complete original turns, custody and actual access."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Leg:
    identifier: str
    tail: str
    endpoints: tuple[str,str]
    distance: float
    ordinary_paid_occupied_due_passengers: bool
    scheduled_full_and_all_approved_places_occupied_with_bags: bool
    approved_with_same_aircraft_and_scope: bool
    assigned_pilot_aboard: bool

    def qualifies(self,crewless):
        return (self.ordinary_paid_occupied_due_passengers and self.approved_with_same_aircraft_and_scope
                and self.endpoints[0]!=self.endpoints[1] and 10<=self.distance<=60
                and (not crewless or not self.assigned_pilot_aboard))


@dataclass(frozen=True)
class Turn:
    identifier: str
    site: str
    season: str
    ordinal: int
    minutes_from_stand_to_actual_successor_movement: float | None
    use_same_tail_and_original_successor: bool
    original_accepted_bag_handling_qualified: bool
    assigned_pilot_aboard: bool
    verified_closure_retention_and_destination_custody: bool
    automated_bag_placement_and_extraction: bool
    due_charge_and_all_approved_checks_complete: bool
    legitimate_access_and_restraints: bool

    def bags(self,auto):
        return (self.original_accepted_bag_handling_qualified and self.verified_closure_retention_and_destination_custody
                and (not auto or self.automated_bag_placement_and_extraction))

    def qualifies(self,minutes,auto,crewless):
        return (self.bags(auto) and self.use_same_tail_and_original_successor
                and self.minutes_from_stand_to_actual_successor_movement is not None
                and 0<self.minutes_from_stand_to_actual_successor_movement<=minutes
                and self.due_charge_and_all_approved_checks_complete and self.legitimate_access_and_restraints
                and (not crewless or not self.assigned_pilot_aboard))


@dataclass(frozen=True)
class Assistance:
    original_request: str
    safely_completed_booked_window: bool
    actual_authorized_powered_transfer: bool
    site: str


@dataclass(frozen=True)
class Service:
    places: int
    load_kg: int
    independent_authority_and_loaded_egress: bool
    one_ordinary_operator_one_booked_configuration_before_cutoff: bool
    dates_denominators_and_measurement_verified: bool
    original_legs: tuple[Leg,...]
    original_turns: tuple[Turn,...]
    original_assisted: tuple[Assistance,...]
    staffed_fallback_with_appropriate_qualified_person: bool

    def route(self,places,crewless):
        if not (self.places>=places and self.load_kg>=places*100
                and self.independent_authority_and_loaded_egress and self.one_ordinary_operator_one_booked_configuration_before_cutoff
                and self.dates_denominators_and_measurement_verified
                and len({v.identifier for v in self.original_legs})==len(self.original_legs)):
            return False
        legs=tuple(v for v in self.original_legs if v.qualifies(crewless))
        if len(legs)<1000 or len({v.tail for v in legs})<2:
            return False
        pairs={}
        for leg in legs:
            key=tuple(sorted(leg.endpoints))
            total,filled=pairs.get(key,(0,0))
            pairs[key]=total+1,filled+int(leg.scheduled_full_and_all_approved_places_occupied_with_bags)
        eligible={p:f for p,(n,f) in pairs.items() if n>=100 and f>0}
        return (len(eligible)>=2 and len({s for p in eligible for s in p})>=3
                and sum(eligible.values())>=100)

    def assists(self,powered=False):
        requests=self.original_assisted
        successes=tuple(a for a in requests if a.safely_completed_booked_window)
        return (len({a.original_request for a in requests})==len(requests)>=20
                and len(successes)>=.90*len(requests)
                and (not powered or self.staffed_fallback_with_appropriate_qualified_person and
                    len({a.site for a in successes if a.actual_authorized_powered_transfer})>=2))

    def turns(self,minutes=20,auto=True,crewless=False):
        entries=self.original_turns
        if len(entries)!=200 or len({r.identifier for r in entries})!=200:
            return False
        sites={r.site for r in entries}
        seasons={r.season for r in entries}
        if len(sites)!=2 or len(seasons)!=2:
            return False
        for site in sites:
            local=tuple(t for t in entries if t.site==site)
            if sum(t.bags(auto) for t in local)<90 or sum(t.qualifies(minutes,auto,crewless) for t in local)<90:
                return False
            for season in seasons:
                group=tuple(t.ordinal for t in local if t.season==season)
                if set(group)!=set(range(1,51)) or len(group)!=50:
                    return False
        return sum(t.qualifies(minutes,auto,crewless) for t in entries)>=180

    def full(self,places=4,minutes=20,auto=True,crewless=False,powered=False):
        return self.route(places,crewless) and self.turns(minutes,auto,crewless) and self.assists(powered)
