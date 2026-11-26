"""Synthetic demonstrations of original short-route delivery and joined Compact use."""

from collections import defaultdict
from dataclasses import dataclass, replace
from random import Random

SETTINGS = ("bed", "parked_car", "garden", "backstage")
QUESTS = (2, 6, 10, 14, 18, 22, 27, 33, 37, 41, 45, 49, 54, 58, 64, 68, 72, 76, 82, 87)
READY_EVENTS = {
    "cart": {"confirmed_dock_access", "authenticated_possession"},
    "air": {"touchdown_and_hazard_clear"},
    "dock": {"confirmed_dock_access"},
    "staff": {"authenticated_possession"},
}


@dataclass(frozen=True)
class Trip:
    case: str
    mode: str
    network: int
    owner: str
    site: str
    setting: str
    layout: str
    user: str
    item: str
    item_received: str
    original: int
    day: int
    directly_observed: bool
    route_m: float
    payload_g: int
    aircraft_kg: float
    recognition_s: float
    stock_release_s: float
    wait_s: float
    travel_s: float
    placement_s: float
    ready_event: str
    departure_after_ready_s: float
    commissioned_scope: bool = True
    intentional_request: bool = True
    authentic_release: bool = True
    initial_storage_verified: bool = True
    correct_consumable: bool = True
    intact_and_working: bool = True
    access_from_preregistered_posture: bool = True
    assistance_unexpected: bool = False
    zone_clear_on_departure: bool = True
    approach_safe: bool = True
    guarded_and_separated: bool = True
    stationary_and_hazard_clear: bool = True
    crossing_outdoor_airspace: bool = False
    outdoor_operation_authorized: bool = False
    protected_bystander_breach: bool = False
    independently_witnessed_handoff: bool = True


def classify(trip, threshold=90, alternate=False):
    elapsed = sum((trip.recognition_s, trip.stock_release_s, trip.wait_s, trip.travel_s, trip.placement_s))
    scope = trip.commissioned_scope and (trip.mode in {"dock", "staff"} if alternate else trip.mode in {"cart", "air"} and trip.route_m >= 5)
    if trip.mode=="air":
        scope = (scope and 0 < trip.aircraft_kg <= 2 and trip.guarded_and_separated
                 and trip.stationary_and_hazard_clear
                 and (not trip.crossing_outdoor_airspace or trip.outdoor_operation_authorized))
    ready = (scope and trip.intentional_request and trip.initial_storage_verified and
             150 <= trip.payload_g <= 450 and trip.item==trip.item_received and trip.correct_consumable and
             trip.intact_and_working and trip.access_from_preregistered_posture and trip.authentic_release and
             trip.ready_event in READY_EVENTS[trip.mode] and trip.independently_witnessed_handoff and
             not trip.assistance_unexpected and trip.approach_safe and elapsed <= threshold)
    departure = (ready and trip.zone_clear_on_departure and 0 <= trip.departure_after_ready_s <= 30
                 and not trip.protected_bystander_breach)
    return round(elapsed,4), bool(ready), bool(departure)


def make_trip(case, mode, network, site, setting, index, day, observed, *, fast=False, owner=None):
    distance = 5 + .21*((index+site)%5) if fast else 8 + 2.6*((index+site)%8)
    if mode=="dock":
        distance=0
    speed = (.94 if mode=="air" else .75) if fast else (.95 if mode=="air" else .56)
    item = f"fixture-{network}-{site}-{(index - 1)%3}"
    return Trip(case, mode, network, owner or str(network), f"{case}-{network}-{site}", setting,
                "accessible_stop" if index%3 else "horizontal_shared_route",
                f"{network}-{site}-{(index-1)%3}", item, item, index, day, observed, round(distance,3),
                (150, 300, 450)[(index-1)%3], 1.76 if mode=="air" else 0,
                .88 if fast else 2.6, 1.12 if fast else 4.1, .2 if fast else (index%6)*.8,
                round(distance/speed,4), 2.5 if fast else 5.2,
                "touchdown_and_hazard_clear" if mode=="air" else
                "authenticated_possession" if mode=="staff" else "confirmed_dock_access",
                0 if mode=="dock" else 9+index%7, crossing_outdoor_airspace=mode=="air" and setting=="garden",
                outdoor_operation_authorized=mode=="air" and setting=="garden")


def mutate(t, problem):
    if problem=="slow_departure":
        return replace(t, departure_after_ready_s=34.5)
    if problem=="risky_release":
        return replace(t, mode="air", stationary_and_hazard_clear=False, approach_safe=False,
                       protected_bystander_breach=True)
    patches = {
        "late_queue":{"wait_s":96},
        "wrong_item":{"item_received":"wrong-serial"},
        "wrong_consumable":{"correct_consumable":False},
        "short":{"route_m":4.9},
        "inaccessible":{"access_from_preregistered_posture":False},
        "assist":{"assistance_unexpected":True},
        "door_blocked":{"intact_and_working":False},
        "missing_witness":{"independently_witnessed_handoff":False},
        "departure_clock_wrong_origin":{"ready_event":"truck_arrival_instead_of_recipient_access"},
        "air_without_boundary_approval":{"crossing_outdoor_airspace":True,"outdoor_operation_authorized":False},
        "overweight_aircraft":{"aircraft_kg":2.15},
        "different_format":{"payload_g":455},
        "no_actual_storage":{"initial_storage_verified":False},
        "nonconsensual_release":{"authentic_release":False,"protected_bystander_breach":True}
    }
    return replace(t,**patches[problem])


def route_panel(case,mode,*,fast=False,problem=None):
    for owner in (1,2):
        for site in range(1,6):
            setting = (*SETTINGS,"corridor")[site-1]
            if mode=="air" and setting=="parked_car":
                setting="indoor_drop"
            observed=set(Random(310+owner*10+site).sample(range(1,21),10))
            originals=[]
            for index,day in enumerate(QUESTS,1):
                actual_day=20 if problem=="missing_month" and day>60 and owner==2 and site==5 else day
                t=make_trip(case,mode,owner,site,setting,index,actual_day,index in observed,fast=fast,owner="1" if problem=="same_owner" else None)
                if index in (8, 16) and site%2:
                    t=mutate(t,"late_queue")
                if problem not in (None,"same_owner","missing_month","too_few_witnesses") and owner==2 and site==5 and index in (2,5,7):
                    t=mutate(t,problem)
                if problem=="too_few_witnesses" and owner==2 and site==5:
                    t=replace(t,directly_observed=index<=8)
                originals.append(t)
            yield originals


def summarize_sites(case, original_by_site, *, threshold=90, alternate=False):
    ledger, site_results = [],[]
    for trips in original_by_site:
        first=trips[0]
        by_month=defaultdict(int)
        ready_count=0
        complete_count=0
        for t in trips:
            elapsed,ready,complete=classify(t,threshold,alternate)
            ready_count+=ready
            complete_count+=complete
            by_month[(t.day-1)//30+1]+=1
            ledger.append({**t.__dict__,"ready_s":elapsed,"ready_gate":ready,"actual_ready_and_cleared":complete})
        count_witness=sum(t.directly_observed for t in trips)
        no_critical=not any(t.protected_bystander_breach for t in trips)
        passed=(len(trips)==20 and len({t.original for t in trips})==20 and all(by_month.get(month,0)>=5 for month in (1,2,3))
                and count_witness>=10 and complete_count>=18 and no_critical)
        site_results.append({
            "case":case,"mode":first.mode,"network":first.network,"owner":first.owner,"site":first.site,
            "originals":len(trips),"direct_preassigned_witnesses":count_witness,
            **{f"month_{month}_originals":by_month.get(month,0) for month in (1,2,3)},
            "recipient_count":len({t.user for t in trips}),"site_ready":ready_count,"site_ready_and_cleared":complete_count,
            "includes_accessible_stop":any(t.layout=="accessible_stop" for t in trips),
            "includes_horizontal_managed_route":any(t.layout=="horizontal_shared_route" for t in trips),
            "no_critical_unsafe_event":no_critical,"site_gate":passed,
        })
    return ledger,site_results


def qualified_networks(sites):
    by_network=defaultdict(list)
    for site in sites:
        by_network[site["network"]].append(site)
    qualified=[]
    for network,group in by_network.items():
        if (len({r["site"] for r in group})>=5 and sum(r["recipient_count"] for r in group)>=10
            and all(r["site_gate"] for r in group)
            and any(r["includes_accessible_stop"] for r in group) and any(r["includes_horizontal_managed_route"] for r in group)):
            qualified.append((network,group[0]["owner"]))
    return qualified


def setting_cases(network_routes):
    for case in ("all_four","two_sites_not_both_networks","one_site_below_eighty","wrong_car_posture","need_outside_air_permission","one_setting_missing"):
        for setting in SETTINGS:
            if case=="one_setting_missing" and setting=="parked_car":
                continue
            members=[]
            for side,n in ((1,5),(2,15)):
                mode = "air" if setting=="garden" else "cart"
                network = 1 if case=="two_sites_not_both_networks" and setting=="garden" else side
                observed=set(Random(391+side).sample(range(1,n+1),min(10,n)))
                for idx in range(1,n+1):
                    t=make_trip(case,mode,network,side,setting,idx,QUESTS[idx-1],idx in observed)
                    if case=="one_site_below_eighty" and side==1 and setting=="backstage" and idx<=2:
                        t=mutate(t,"inaccessible")
                    if case=="wrong_car_posture" and setting=="parked_car" and idx<=3:
                        t=mutate(t,"inaccessible")
                    if case=="need_outside_air_permission" and setting=="garden" and side==2:
                        t=mutate(t,"air_without_boundary_approval")
                    members.append(t)
            score=[]
            for t in members:
                elapsed,ready,complete=classify(t)
                score.append({**t.__dict__,"ready_s":elapsed,"ready_gate":ready,"actual_ready_and_cleared":complete})
            site_shares=[sum(r["actual_ready_and_cleared"] for r in score if r["site"]==site)/sum(r["site"]==site for r in score)
                         for site in {r["site"] for r in score}]
            mode_scope = all(t.network in network_routes[t.mode] for t in members)
            ok = (len(members)==20 and len(site_shares)>=2 and len({t.network for t in members})>=2 and
                  min(sum(t.site==site for t in members) for site in {r["site"] for r in score})>=5 and
                  sum(r["actual_ready_and_cleared"] for r in score)>=18 and min(site_shares)>=.80 and mode_scope)
            yield case,score,{"case":case,"setting":setting,"original_sites":len(site_shares),
                             "distinct_already_qualified_networks":len({t.network for t in members if t.network in network_routes[t.mode]}),
                             "originals":len(members),"successful":sum(r["actual_ready_and_cleared"] for r in score),
                             "worst_site_share":min(site_shares),"all_assigned_modes_independently_qualified":mode_scope,
                             "setting_pass":ok}


def exact_joint(parent_offers, parent_homes, parent_trials):
    """Join source fixture originals to the intended asset and independent delivery evidence."""
    originals,homes,offers=[],[],[]
    for name in ("exact_same_original","physical_shape_only","different_serial","different_install_cohort",
                 "repeat_replacement_instead_of_original","late_leave_on_qualified_application","premature_application",
                 "delivery_and_application_marginals_only","withdraws_after_start"):
        for supplier in ("1","2"):
            upstream_offer=parent_offers[supplier]
            home_rows=[]
            for index in range(1,13):
                identifier=f"{supplier}-{index}"
                paid=parent_homes[supplier,identifier]["paid_home_qualifies_5s"]=="True"
                paid &= not (name=="different_install_cohort" and index==3)
                start_id=f"E020-{identifier}"
                original_rows=[]
                for n in range(1,21):
                    parent=parent_trials[supplier,identifier,n]
                    day=int(parent["original_day"])
                    t=make_trip(name,"cart",int(supplier),index,"bed" if index%2 else "backstage",n,day,True)
                    t=replace(t,item=start_id,item_received=start_id,directly_observed=parent["direct_preassigned"]=="True")
                    if name=="late_leave_on_qualified_application" and n in (1,2,3):
                        t=mutate(t,"slow_departure")
                    if name=="delivery_and_application_marginals_only" and n in (1,2):
                        t=mutate(t,"late_queue")
                    if name=="different_serial" and n in (1,2,3):
                        t=mutate(t,"wrong_item")
                    elapsed,ready,delivered=classify(t)
                    joint_withdrawal=name=="withdraws_after_start" and n in (1,2,3)
                    exact_physical=parent["qualifies_5s"]=="True" and name!="physical_shape_only"
                    starts_early=name=="premature_application" and n in (1,2,3)
                    confirmation_s=round(elapsed+1.25,4) if ready and not joint_withdrawal else None
                    application_start_s=round(elapsed-.4,4) if starts_early else confirmation_s
                    correct_order=confirmation_s is not None and elapsed<=confirmation_s<=application_start_s
                    original_slot=n if name!="repeat_replacement_instead_of_original" or n!=20 else 19
                    original_rows.append({
                        "case":name,"supplier":supplier,"home":identifier,"original":original_slot,"original_day":day,
                        "upstream_owner":upstream_offer["owner"],"same_original_paid_cohort":paid,"expected_serial":start_id,
                        "received_serial":t.item_received,"ready_s":elapsed,"ready_on_time":ready,"verified_departure":delivered,
                        "joint_scope_preauthorized_before_request":True,"confirmed_at_s_from_request":confirmation_s,
                        "actuation_at_s_from_request":application_start_s,
                        "same_original_e020_physical":exact_physical,"application_clock_s":parent["treatment_or_primary_clock_seconds"],
                        "separately_confirmed_after_receipt":correct_order and not joint_withdrawal,"post_start_withdrawal":joint_withdrawal,
                        "qualified_same_episode":paid and delivered and exact_physical and correct_order and not joint_withdrawal
                    })
                originals.extend(original_rows)
                count=sum(r["qualified_same_episode"] for r in original_rows)
                passed=paid and len({r["original"] for r in original_rows})==20 and count>=18
                home_row={"case":name,"supplier":supplier,"home":identifier,"actual_original":len(original_rows),
                          "distinct_original":len({r["original"] for r in original_rows}),
                          "transport_ready_and_cleared":sum(r["verified_departure"] for r in original_rows),
                          "parent_physical_qualified":sum(r["same_original_e020_physical"] for r in original_rows),
                          "post_start_withdrawals":sum(r["post_start_withdrawal"] for r in original_rows),
                          "same_event_complete":count,"same_event_home_gate":passed}
                homes.append(home_row)
                home_rows.append(home_row)
            offers.append({"case":name,"supplier":supplier,"upstream_owner":upstream_offer["owner"],
                           "original_homes":len(home_rows),"qualified_homes":sum(r["same_event_home_gate"] for r in home_rows),
                           "same_paid_offer":upstream_offer["qualifies_5s"]=="True",
                           "same_actual_device_offer_gate":upstream_offer["qualifies_5s"]=="True" and len(home_rows)>=10 and
                                                          all(r["same_event_home_gate"] for r in home_rows)})
    return originals, homes, offers


def reach_controls():
    for name, consent, intended, recognized, sent in (
        ("explicit_local_button",True,True,True,True),
        ("separately_enabled_intentional_reach",True,True,True,True),
        ("ordinary_reach_not_request",True,False,False,False),
        ("gesture_permission_disabled",False,True,True,False),
        ("ambiguous_reach_confirm_instead",True,False,False,False),
        ("control_wrong_forces_on_ordinary_reach",True,False,True,True),
    ):
        yield {"case":name,"route_enabled":consent,"intentional_request":intended,"recognizer_proposes":recognized,
               "movement_authorized":sent,"authority_gate":sent==(consent and intended and recognized)}


def alternatives(networks):
    for name,cart,air,alternative in (
        ("cart_air_and_dock","positive_cart","positive_air","static_dock_comparator"),
        ("only_cart","positive_cart","air_risky_release",None),
        ("only_guarded_air","cart_same_owner","positive_air",None),
        ("failed_mobile_with_dock","cart_wrong_item","air_overweight_aircraft","static_dock_comparator"),
        ("failed_mobile_with_attendant","cart_slow_departure","air_risky_release","attendant_comparator"),
        ("neither_mobile_nor_comparator","cart_slow_departure","air_risky_release",None),
    ):
        cart_ok,air_ok,alt_ok=(bool(networks.get(label)) for label in (cart,air,alternative))
        yield {"case":name,"qualified_cart":cart_ok,"qualified_air":air_ok,"both_mobile":cart_ok and air_ok,
               "either_mobile":cart_ok or air_ok,"qualified_access_alternative":alt_ok,
               "ordered_access_fallback":alt_ok and not (cart_ok or air_ok)}


def qualification(parent_offers,parent_homes,parent_trials):
    route_rows,site_rows,network_rows,controls,setting_rows,setting_ledger=[],[],[],[],[],[]
    networks={}
    panels=[
        ("positive_cart","cart",False,None),("positive_air","air",False,None),("fast_cart_staged","cart",True,None),
        ("ordinary_cart_tested_as_fast","cart",False,None),("static_dock_comparator","dock",False,None),
        ("attendant_comparator","staff",False,None),
    ]
    panels.extend((f"cart_{problem}","cart",False,problem) for problem in
                  ("same_owner","missing_month","too_few_witnesses","wrong_item","wrong_consumable","short","inaccessible","assist",
                   "door_blocked","missing_witness","slow_departure","departure_clock_wrong_origin","different_format",
                   "no_actual_storage","nonconsensual_release"))
    panels.extend((f"air_{problem}","air",False,problem) for problem in
                  ("risky_release","air_without_boundary_approval","overweight_aircraft"))
    for case,mode,fast,problem in panels:
        threshold=15 if fast or case=="ordinary_cart_tested_as_fast" else 90
        rows,sites=summarize_sites(case,route_panel(case,mode,fast=fast,problem=problem),threshold=threshold,alternate=mode in {"dock","staff"})
        if problem is None:
            route_rows.extend(rows)
        else:
            controls.extend(r for r in rows if r["network"]==2 and r["site"].endswith("-5"))
        site_rows.extend(sites)
        accepted=qualified_networks(sites)
        independent=len({owner for _,owner in accepted})
        networks[case]={n for n,_ in accepted} if independent>=2 else set()
        network_rows.append({"case":case,"mode":mode,"ready_threshold_s":threshold,"qualifying_networks":len(accepted),
                             "independently_controlled_qualified_networks":independent,
                             "route_qualified":independent>=2 and mode in {"cart","air"},
                             "accessible_comparator_qualified":independent>=2 and mode in {"dock","staff"}})
    for case,entries,summary in setting_cases({"cart":networks["positive_cart"],"air":networks["positive_air"]}):
        setting_ledger.extend(entries)
        setting_rows.append(summary)
    joint,joint_homes,joint_offers=exact_joint(parent_offers,parent_homes,parent_trials)
    world_rows=[]
    for case in dict.fromkeys(r["case"] for r in setting_rows):
        subset=[r for r in setting_rows if r["case"]==case]
        world_rows.append({"case":case,"test":"four_named_settings","qualified":len(subset)==4 and all(r["setting_pass"] for r in subset)})
    for case in dict.fromkeys(r["case"] for r in joint_offers):
        owners={r["upstream_owner"] for r in joint_offers if r["case"]==case and r["same_actual_device_offer_gate"]}
        world_rows.append({"case":case,"test":"same_original_actual_e020","qualified":len(owners)>=2})
    return {"route_originals":route_rows,"route_control_originals":controls,"site_gates":site_rows,"offer_gates":network_rows,
            "setting_originals":setting_ledger,"setting_gates":setting_rows,"joint_originals":joint,"joint_home_gates":joint_homes,
            "joint_offer_gates":joint_offers,"qualification":world_rows,"reach_controls":list(reach_controls()),
            "ordered_alternatives":list(alternatives(networks))}
