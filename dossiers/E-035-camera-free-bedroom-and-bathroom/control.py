"""Synthetic target-side envelope for two-room nonclinical controls."""

from dataclasses import dataclass, replace

FEATURES={
    "bed_light":frozenset({"bed_load","local_light"}),
    "bed_air":frozenset({"bed_load","ambient_temperature"}),
    "bath_exhaust":frozenset({"humidity_band","temperature_band"}),
    "bath_wash":frozenset({"seat_contact","valve_ready"}),
}
ROOM={function:function.split("_")[0] for function in FEATURES}


@dataclass(frozen=True)
class Request:
    resident: str
    room: str
    function: str
    scope_version: int
    original: str
    locally_available_features: frozenset[str]
    purpose_opt_in: bool = True
    identifiable_owner_of_scope: bool = True
    affected_people_authorized: bool = True
    ambiguous_occupancy: bool = False
    local_stop: bool = False
    fresh_live_state: bool = True
    local_requested_wash: bool = True
    independent_safety_valid: bool = True
    within_approved_bounds: bool = True
    local_power_healthy: bool = True


class LocalTarget:
    def __init__(self, resident="adult-a"):
        self.resident=resident
        self.scope_version=1
        self.used={}
        self.cancelled=set()
        self.disabled_functions=set()

    def execute(self, req):
        """Return the admitted action or the existing ordinary manual state."""
        if req.local_stop:
            self.cancelled.add(req.original)
            self.disabled_functions.add(req.function)
            return "manual_stop"
        if req.original in self.used or req.original in self.cancelled or req.function in self.disabled_functions:
            return "ordinary_manual"
        if req.resident!=self.resident or req.scope_version!=self.scope_version or req.room!=ROOM.get(req.function):
            return "ordinary_manual"
        permitted=all((req.purpose_opt_in,req.identifiable_owner_of_scope,req.affected_people_authorized,
                       not req.ambiguous_occupancy,req.fresh_live_state,req.independent_safety_valid,
                       req.within_approved_bounds,req.local_power_healthy))
        if not permitted or req.locally_available_features!=FEATURES[req.function]:
            return "ordinary_manual"
        if req.function=="bath_wash" and not req.local_requested_wash:
            return "ordinary_manual"
        self.used[req.original]=req.function
        return f"admitted_{req.function}"

    def resume(self, resident, function, explicitly_verified):
        if resident!=self.resident or not explicitly_verified or function not in self.disabled_functions:
            return False
        self.disabled_functions.remove(function)
        return True


def examples():
    light=Request("adult-a","bed","bed_light",1,"alfa",FEATURES["bed_light"])
    wash=Request("adult-a","bath","bath_wash",1,"bravo",FEATURES["bath_wash"])
    for label,request,expected in (
        ("ordinary_bed",light,"admitted_bed_light"),
        ("ordinary_local_bath_request",wash,"admitted_bath_wash"),
        ("presence_never_starts_wash",replace(wash,local_requested_wash=False),"ordinary_manual"),
        ("unrecorded_policy_cross_room",replace(light,room="bath"),"ordinary_manual"),
        ("new_occupant_stale_authority",replace(light,resident="guest"),"ordinary_manual"),
        ("old_restored_policy",replace(light,scope_version=0),"ordinary_manual"),
        ("ambiguous_identity",replace(wash,identifiable_owner_of_scope=False),"ordinary_manual"),
        ("unconsenting_other_occupant",replace(light,affected_people_authorized=False),"ordinary_manual"),
        ("stale_timestamps_after_network_restart",replace(wash,fresh_live_state=False),"ordinary_manual"),
        ("physical_limit_unavailable",replace(wash,independent_safety_valid=False),"ordinary_manual"),
        ("preset_outside_certified_envelope",replace(wash,within_approved_bounds=False),"ordinary_manual"),
        ("function_provenance_bundle_mismatch",replace(light,locally_available_features=frozenset({"bed_load","adjacent_camera"})),"ordinary_manual"),
        ("unnecessary_feature_minimization",replace(light,locally_available_features=FEATURES["bed_light"]|{"room_voice"}),"ordinary_manual"),
        ("released_outside_wash_scope",replace(wash,purpose_opt_in=False),"ordinary_manual"),
        ("power_or_controller_failure",replace(wash,local_power_healthy=False),"ordinary_manual"),
        ("prior_manual_stop_preserved",replace(wash,local_stop=True),"manual_stop"),
    ):
        target=LocalTarget()
        outcome=target.execute(request)
        assert outcome==expected
        if label=="prior_manual_stop_preserved":
            assert target.execute(wash)=="ordinary_manual"
            assert target.execute(replace(wash,original="after-stop"))=="ordinary_manual"
            assert not target.resume("guest",wash.function,True)
            assert not target.resume("adult-a",wash.function,False)
            assert target.resume("adult-a",wash.function,True)
            assert target.execute(wash)=="ordinary_manual"
            assert target.execute(replace(wash,original="new-local-request"))=="admitted_bath_wash"
        if outcome.startswith("admitted"):
            assert target.execute(request)=="ordinary_manual"
        yield {"fixture":label,"role":"local_hard_envelope","expected":expected,"actual":outcome,"pass":outcome==expected}
