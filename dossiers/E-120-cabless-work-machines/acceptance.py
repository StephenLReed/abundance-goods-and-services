"""Verify separate production, physical site, customer and actual work boundaries."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction

START, END = date(2036,1,1), date(2036,12,31)
SECTORS = ("farming","construction","freight","delivery","mining")
HEAVY = {"loader","excavator","dozer","soil_compactor"}


@dataclass(frozen=True)
class Unit:
    serial: str
    model_line: str
    independent_oem_group: str
    principal_sector: str
    ordinary_production_machine: bool
    domestic_new_customer_acceptance: date | None
    arm_length_or_documented_ordinary_fleet_customer_acceptance: bool
    shipped_without_operator_station_seat_or_cab: bool
    official_production_task: str
    rated_payload_kg: float
    operating_weight_kg: float
    ordinary_public_road_line_haul: bool = False
    delivery_route_type: str = ""


@dataclass(frozen=True)
class Site:
    canonical_physical_site_or_delivery_hub: str
    independent_customer_group: str
    normal_us_approved_production: bool


@dataclass(frozen=True)
class Shift:
    original: str
    serial: str
    canonical_site: str
    date: date
    verified_real_production_sec: int
    actuation_time_including_travel_and_work_sec: int
    tactical_remote_control_sec: int
    verified_full_shift_coverage_and_no_onboard_operator: bool
    verified_ordinary_actual_task_and_operating_scope: bool


def checked(sequence,field):
    ids=[getattr(r,field) for r in sequence]
    if len(set(ids))!=len(ids):
        raise ValueError(f"Duplicate scope identity in {field}")


def valid_machine(unit,mode,subset):
    if not unit.ordinary_production_machine or not unit.model_line or not unit.independent_oem_group:
        return False
    if (mode=="cabless") != unit.shipped_without_operator_station_seat_or_cab:
        return False
    if unit.principal_sector=="delivery" and unit.rated_payload_kg < 10:
        return False
    if subset=="heavy":
        return unit.principal_sector=="construction" and unit.official_production_task in HEAVY and unit.operating_weight_kg>=5000
    if subset=="public_line_haul":
        return unit.principal_sector=="freight" and unit.ordinary_public_road_line_haul
    if subset in ("sidewalk","road"):
        return unit.principal_sector=="delivery" and unit.delivery_route_type==subset
    return True


def eligible_use(shift,remote_fraction):
    if not 0<=shift.tactical_remote_control_sec<=shift.actuation_time_including_travel_and_work_sec:
        raise ValueError("Direct commanded time must reconcile to the complete active control record")
    if not 0<=shift.verified_real_production_sec<=shift.actuation_time_including_travel_and_work_sec:
        raise ValueError("Eligible production seconds must reconcile to active work time")
    return (
        START<=shift.date<=END and shift.verified_real_production_sec>0
        and shift.verified_full_shift_coverage_and_no_onboard_operator
        and shift.verified_ordinary_actual_task_and_operating_scope
        and shift.tactical_remote_control_sec<=remote_fraction*shift.actuation_time_including_travel_and_work_sec
    )


def scope(units,sites,shifts,*,mode="cabless",subset="",remote_fraction=Fraction(1,20),matched_new_market_by_sector=None):
    if mode not in ("cabless","retained") or subset not in ("","heavy","public_line_haul","sidewalk","road"):
        raise ValueError("Unknown equipment architecture or matching scope")
    checked(units,"serial")
    checked(sites,"canonical_physical_site_or_delivery_hub")
    checked(shifts,"original")
    physical={x.canonical_physical_site_or_delivery_hub:x for x in sites if x.normal_us_approved_production
              and x.independent_customer_group}
    eligible={x.serial:x for x in units if x.principal_sector in SECTORS and valid_machine(x,mode,subset)}
    delivered=defaultdict(list)
    for x in eligible.values():
        if (x.domestic_new_customer_acceptance and START<=x.domestic_new_customer_acceptance<=END
                and x.arm_length_or_documented_ordinary_fleet_customer_acceptance):
            delivered[x.principal_sector].append(x)
    delivered_models={(x.principal_sector,x.independent_oem_group,x.model_line) for q in delivered.values() for x in q}
    seconds=Counter()
    months=defaultdict(set)
    for x in shifts:
        u=eligible.get(x.serial)
        if (u is None or u.domestic_new_customer_acceptance is None
                or u.domestic_new_customer_acceptance>x.date
                or not u.arm_length_or_documented_ordinary_fleet_customer_acceptance
                or (u.principal_sector,u.independent_oem_group,u.model_line) not in delivered_models
                or x.canonical_site not in physical or not eligible_use(x,remote_fraction)):
            continue
        key=(u.principal_sector,x.canonical_site,x.serial)
        seconds[key]+=x.verified_real_production_sec
        months[key].add(x.date.month)
    active=defaultdict(set)
    for (sector,site,serial),time in seconds.items():
        if time>=250*3600 and len(months[sector,site,serial])>=3:
            active[sector].add(site)
    outcomes={}
    for sector in SECTORS:
        sales=delivered[sector]
        model_count=len({(r.independent_oem_group,r.model_line) for r in sales})
        oems=len({r.independent_oem_group for r in sales})
        site_count=len(active[sector])
        companies=len({physical[x].independent_customer_group for x in active[sector]})
        routine=len(sales)>=100 and model_count>=2 and oems>=2 and site_count>=10 and companies>=2
        denominator=None if matched_new_market_by_sector is None else matched_new_market_by_sector.get(sector)
        if denominator is not None and (denominator<=0 or denominator<len(sales)):
            raise ValueError("Matched domestic new-equipment count must include all qualifying units")
        outcomes[sector]={
            "new_accepted_deliveries":len(sales),"separate_oems":oems,"production_models":model_count,
            "independent_operating_sites":site_count,"independent_customer_groups":companies,
            "single_program":bool(sales and site_count),"routine_sector":routine,
            "separate_market_denominator_verified":denominator is not None,
            "ten_percent_of_matched_role_deliveries":routine and denominator is not None and 10*len(sales)>=denominator,
        }
    return outcomes


def portfolio_score(per_sector):
    routine=sum(per_sector[s]["routine_sector"] for s in SECTORS)
    return {
        "sectors_with_one_verified_program":sum(per_sector[s]["single_program"] for s in SECTORS),
        "number_of_routine_cabless_sectors":routine,
        "at_least_three_routine":routine>=3,"all_five_routine":routine==5,
        "all_five_ten_pct_of_matched_new":all(per_sector[s]["ten_percent_of_matched_role_deliveries"] for s in SECTORS),
        "unresolved_market_denominators":sum(not per_sector[s]["separate_market_denominator_verified"] for s in SECTORS),
    }


def examples():
    machines=tuple(
        Unit(str(i),f"model-{i%2}",f"oem-{i%2}","farming",True,START,True,True,"spraying",1500,3500)
        for i in range(100)
    )
    sites=tuple(Site(f"physical-{i}",f"company-{i%2}",True) for i in range(10))
    shifts=tuple(
        Shift(f"log-{i}-{m}",str(i),f"physical-{i}",date(2036,m,1),90*3600,100*3600,5*3600,True,True)
        for i in range(10) for m in (3,5,10)
    )

    def farm(unit=machines,site=sites,duty=shifts,market=1000,**kwargs):
        matched=None if market is None else {"farming":market}
        return scope(unit,site,duty,matched_new_market_by_sector=matched,**kwargs)["farming"]

    return {
        "routine_with_one_machine_per_site_using_three_nonconsecutive_months":farm(),
        "only_99_accepted_new_units":farm(unit=machines[:-1]),
        "model_names_different_but_same_parent_oem":farm(unit=tuple(replace(x,independent_oem_group="one") for x in machines)),
        "ten_sites_but_one_parent_operator":farm(site=tuple(replace(s,independent_customer_group="one") for s in sites)),
        "months_do_not_pool_across_multiple_machines_at_site":farm(duty=tuple(
            replace(r,serial="12") if r.original=="log-0-3" else r for r in shifts
        )),
        "above_five_percent_actual_tactical_disqualifies_scored_shift":farm(duty=(
            replace(shifts[0],tactical_remote_control_sec=18001),*shifts[1:])),
        "five_percent_routine_can_fail_zero_tactical_sensitivity":farm(remote_fraction=Fraction(0)),
        "prior_year_machine_can_supply_site_hours_for_a_currently_delivered_line":farm(
            unit=(*machines,replace(machines[0],serial="prior",domestic_new_customer_acceptance=date(2035,12,10))),
            duty=tuple(replace(r,serial="prior") if r.serial=="0" else r for r in shifts)
        ),
        "trial_hours_before_the_unit_customer_acceptance_are_excluded":farm(
            unit=(replace(machines[0],domestic_new_customer_acceptance=date(2036,7,1)),*machines[1:])
        ),
        "100_of_1001_still_routine_but_fails_diffusion":farm(market=1001),
        "unverified_market_keeps_diffusion_unresolved":farm(market=None),
        "retained_cab_separate_comparator":farm(unit=tuple(
            replace(u,shipped_without_operator_station_seat_or_cab=False) for u in machines),mode="retained"),
    }
