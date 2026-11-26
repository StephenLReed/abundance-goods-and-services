"""Synthetic E-012 evidence gates for independently authorized orbital service programs."""

from collections import Counter
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class CargoTrip:
    mission: str
    depot: str = "independent-approved-depot"
    program: str = "original-approved-carrier"
    eligible_crewless_recovered_large_ship: bool = True
    independently_verified_target_class_and_docking: bool = True
    original_upmass_verified_kg: int = 850
    original_downmass_received_on_earth_kg: int = 410
    e011_carried_instrument_diagnostic_passed: bool = False
    in_original_twelve_month_window: bool = True


@dataclass(frozen=True)
class Job:
    job: str
    original_client: str
    independently_recorded_plane_class: str
    case_type: str = "module_exchange"
    originally_eligible_and_scheduled: bool = True
    owner_and_flight_permission_verified: bool = True
    attempted: bool = True
    physically_verified_completed: bool = True
    heavy_direct: bool = False
    original_dependency_on_heavy_support: bool = True
    independently_logged_automated_tender: bool = True
    named_servicing_depot: str = "independent-approved-depot"
    verified_depot_departure_with_tools_or_spares: bool = True
    returned_tender_or_retrieved_hardware_verified: bool = True
    in_original_twelve_month_window: bool = True


def qualify_cargo(trips):
    eligible = [r for r in trips if r.in_original_twelve_month_window and r.eligible_crewless_recovered_large_ship
                and r.independently_verified_target_class_and_docking
                and r.original_upmass_verified_kg > 0 and r.original_downmass_received_on_earth_kg > 0]
    distinct = {r.mission for r in eligible}
    aligned = {(r.depot,r.program) for r in eligible}
    if len(distinct) == len(eligible) and len(distinct) >= 2 and len(aligned) == 1 and any(r.e011_carried_instrument_diagnostic_passed for r in eligible):
        return eligible[0].depot
    return None


def score(trips, jobs, contractual_or_public_service_commitment):
    original = [r for r in jobs if r.originally_eligible_and_scheduled and r.in_original_twelve_month_window]
    attempted = [r for r in original if r.attempted]
    cleared = [r for r in attempted if r.owner_and_flight_permission_verified and r.physically_verified_completed
               and r.case_type in {"hardware_restored","module_exchange","approved_removal"}]
    trusted = {}
    for row in cleared:
        trusted.setdefault(row.original_client, row)
    unique = list(trusted.values())
    approved_depot = qualify_cargo(trips)
    depot = [r for r in unique if approved_depot is not None and r.named_servicing_depot == approved_depot
             and r.independently_logged_automated_tender and r.verified_depot_departure_with_tools_or_spares
             and r.returned_tender_or_retrieved_hardware_verified]
    counted_depot_planes = {r.independently_recorded_plane_class for r in depot}
    pilot = approved_depot is not None and contractual_or_public_service_commitment and len(depot) >= 10
    heavy = sum(r.original_dependency_on_heavy_support for r in depot)
    direct = [r for r in unique if r.heavy_direct]
    tenders = [r for r in unique if r.independently_logged_automated_tender and not r.heavy_direct]
    independent = [r for r in tenders if not r.original_dependency_on_heavy_support]
    direct_qualified = len(direct)>=110 and len({r.independently_recorded_plane_class for r in direct})>=4
    carrier_qualified = (len(tenders)>=110 and len({r.independently_recorded_plane_class for r in tenders})>=4
                         and sum(r.original_dependency_on_heavy_support for r in tenders)>len(tenders)/2)
    counts = Counter(r.case_type for r in unique)
    return {"original_eligible_jobs":len(original),"original_attempts":len(attempted),
            "unique_original_clients_with_verified_physical_effect":len(unique),"duplicate_success_visits_not_counted":len(cleared)-len(unique),
            "actual_restorations":counts["hardware_restored"],"actual_module_exchanges":counts["module_exchange"],
            "verified_approved_removed_clients":counts["approved_removal"],"distinct_approved_depot_clients":len(depot),
            "depot_clients_plane_classes_with_actual_completed_jobs":len(counted_depot_planes),
            "independent_subscale_depot_pilot":pilot,
            "generic_110_job_and_four_plane_heavy_direct_delivery":direct_qualified,
            "generic_110_job_and_four_plane_carrier_supported_delivery":carrier_qualified,
            "generic_110_job_and_four_plane_depot_delivery":pilot and len(depot)>=110 and len(counted_depot_planes)>=4
            and heavy>len(depot)/2,
            "matched_independently_deployed_tender_service_ordered":not (direct_qualified or carrier_qualified)
            and len(independent)>=110 and len({r.independently_recorded_plane_class for r in independent})>=4}


def samples():
    a = CargoTrip("mission-01",e011_carried_instrument_diagnostic_passed=True)
    b = CargoTrip("mission-02")
    original = [Job(f"task-{i}", f"synthetic-client-{i}",f"synthetic-pool-{i%4}") for i in range(110)]
    variants = (
        ("independent_depot_and_qualified_jobs",(a,b),original,True),
        ("one_approved_round_trip",(a,),original,True),
        ("single_plane_can_qualify_for_pilot",(a,b),[replace(j,independently_recorded_plane_class="pool-a") for j in original],True),
        ("repeat_visits_on_same_assets",(a,b),[replace(j,original_client=f"synthetic-client-{i%9}") for i,j in enumerate(original)],True),
        ("optical_inspection_alone_is_not_physical_work",(a,b),[replace(j,case_type="inspection_only") for j in original],True),
        ("old_incidental_inventory_is_insufficient",(a,b),[replace(j,original_dependency_on_heavy_support=False) for j in original],True),
        ("returned_hardware_or_tender_unverified",(a,b),[replace(j,returned_tender_or_retrieved_hardware_verified=False) for j in original],True),
        ("one_shuttle_loses_docking_witness",(a,replace(b,independently_verified_target_class_and_docking=False)),original,True),
        ("authorized_cargo_and_jobs_without_service_commitment",(a,b),original,False),
        ("return_record_reuses_first_mission_id",(a,replace(b,mission=a.mission)),original,True),
        ("jobs_at_another_unmatched_depot",(a,b),[replace(j,named_servicing_depot="other-depot") for j in original],True),
        ("heavy_support_equals_only_half",(a,b),[replace(j,original_dependency_on_heavy_support=i<55) for i,j in enumerate(original)],True),
        ("unauthorized_client_and_unattempted_job_retained",(a,b),
         [replace(original[0],attempted=False),replace(original[1],owner_and_flight_permission_verified=False),*original[2:]],True),
    )
    for label,trips,jobs,committed in variants:
        yield {"case":label,**score(trips,jobs,committed)}
