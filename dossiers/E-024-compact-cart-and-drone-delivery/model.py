"""Reproduce E-024 physics, qualification fixtures and cash and capacity projections."""

import csv
import json
from math import ceil, exp, factorial, floor, log2
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE / "projections"
PARENT = HERE.parent / "E-020-compact-whole-face-makeup" / "projections"
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, write_rows

from qualification import qualification

INPUT = json.loads((HERE / "assumptions.json").read_text())
TARGET_YEAR = INPUT["target_year"]
EXACT = "exact_compact_attach"


def upstream(file):
    with (PARENT / file).open(newline="") as data:
        yield from csv.DictReader(data)


def qualification_inputs():
    return (
        {r["supplier"]:r for r in upstream("offer_gates.csv") if r["case"]=="five_second_compact"},
        {(r["supplier"],r["home"]):r for r in upstream("home_gates.csv") if r["case"]=="five_second_compact"},
        {(r["supplier"],r["home"],int(r["original_index"])):r for r in upstream("household_trials.csv") if r["case"]=="five_second_compact"},
    )


def cart_and_parent_limits(schedule, cart_accounts, offer, year):
    ready, repeat, foreign = schedule.get(min(year,max(schedule)), (0,0,0))
    cart_us,cart_foreign = cart_accounts.get(min(year,max(cart_accounts)), (0,0))
    usa_limit = min(floor(repeat*offer["us_parent_repeat_fraction"]), floor(cart_us*offer["cart_household_fit_fraction"]))
    export_limit = min(floor(foreign*offer["export_parent_installed_fraction"]), floor(cart_foreign*offer["cart_household_fit_fraction"]))
    return (usa_limit,export_limit), {
        "e020_eligible_us_ready":ready,"e020_expected_us_repeat":repeat,"e020_foreign_installed":foreign,
        "underlying_us_cart_accounts":cart_us,"underlying_foreign_cart_accounts":cart_foreign,
        "higher_tier_ready_us_cap":usa_limit,"higher_tier_ready_export_cap":export_limit,
    }


def ledger(name,offer,case,plan,schedule=None,cart_accounts=None):
    first = offer["first"]
    initial_cost = offer["startup"] * case["cost"]
    if name==EXACT and not any(row[1] for row in schedule.values()):
        for t in range(INPUT["years"]):
            yield zero_year(first+t)
        return
    active=[0,0]
    produced=0
    prior_wc=0
    cash=-initial_cost
    npv=cash
    peak=initial_cost
    for t, desired in enumerate(zip(*plan)):
        year=first+t
        robotic = year>=case["robot_year"]
        prior = active.copy()
        retained = [round(n*(1-case["churn"])) for n in prior]
        if name==EXACT:
            external_cap,external_fields=cart_and_parent_limits(schedule,cart_accounts,offer,year)
        else:
            external_cap=(offer["us_sam"],offer["export_sam"])
            external_fields={}
        caps = tuple(min(a,b) for a,b in zip(external_cap,(offer["us_sam"],offer["export_sam"])))
        if any(a>b for a,b in zip(retained,caps)):
            raise ValueError(f"Declining compatibility requires explicit retirement for {name} in {year}.")
        # Make growing customer cohorts wait behind the declared factory and site limits.
        asset_ratio=offer["assets_per_account"]
        build_limit=offer["robot_build"] if robotic else offer["pre_robot_build"]
        replacements=ceil(sum(prior)*offer["asset_replacement_fraction"]*asset_ratio)
        admits_left=min(offer["site_install_limit"], floor((build_limit-replacements)/asset_ratio))
        if admits_left < 0:
            raise ValueError(f"Replacement demand exceeds asset supply for {name} in {year}.")
        admits=[]
        for i in range(2):
            n=min(desired[i],caps[i]-retained[i],admits_left)
            admits.append(n)
            active[i]=retained[i]+n
            admits_left-=n
        new_asset=ceil(sum(admits)*asset_ratio)
        units=new_asset+replacements
        average_volume=produced+units/2
        # Wright's law for only the learnable difference above the cost floor.
        doubles=max(0, log2(max(average_volume,1)/offer["first_learning_volume"]))
        curve=offer["learning_ratio"]**doubles
        hardware_learnable=(offer["initial_hardware"]-offer["hardware_floor"])*curve
        if robotic:
            hardware_learnable*=1-offer["robotics_hardware_saving"]
        hardware=case["cost"]*(offer["hardware_floor"]+hardware_learnable)
        produced+=units
        account_years=[(last+now)/2 for last,now in zip(prior,active)]
        fee=offer["annual_us_fee"]*case["price"]
        domestic=fee*account_years[0]
        foreign=fee*offer["export_price_fraction"]*account_years[1]
        total=domestic+foreign
        service=sum(account_years)*offer["annual_service"]*case["cost"]*(1-offer["robotics_service_saving"] if robotic else 1)
        onboarding=sum(admits)*offer["field_onboarding"]*case["cost"]
        ongoing=sum(account_years)*offer["clearance_capex_per_account_year"]*case["cost"]
        fixed=offer["fixed_opex_y1"]*(1+offer["fixed_opex_growth"])**t*case["cost"]
        wc=total*INPUT["working_capital"]
        operating_cash=total-service-onboarding-fixed-ongoing-units*hardware-(wc-prior_wc)
        prior_wc=wc
        cash+=operating_cash
        npv+=operating_cash/(1+INPUT["discount"])**(t+1)
        peak=max(peak,-cash)
        yield {
            "year":year,"us_active":active[0],"export_active":active[1],"us_new":admits[0],"export_new":admits[1],
            "us_new_requested":desired[0],"export_new_requested":desired[1],"us_coverage_limit":caps[0],"export_coverage_limit":caps[1],
            "production_limit":build_limit,"year_new_assets":new_asset,"year_replacement_assets":replacements,
            "cumulative_assets_produced":produced,"deployed_robotics":robotic,"asset_cost":round(hardware,2),
            "us_receipts":round(domestic),"export_receipts":round(foreign),"total_receipts":round(total),"annual_service":round(service),
            "field_onboarding":round(onboarding),"fixed_opex":round(fixed),"asset_cash":round(units*hardware),
            "clearance_capex":round(ongoing),"ending_working_capital":round(wc),"startup_cash":round(initial_cost),
            "annual_cash":round(operating_cash),"cumulative_cash":round(cash),"discounted_npv":round(npv),"peak_cash_draw":round(peak),
            **external_fields,
        }


def zero_year(year):
    fields = ("us_active export_active us_new export_new us_new_requested export_new_requested us_coverage_limit export_coverage_limit production_limit "
              "year_new_assets year_replacement_assets cumulative_assets_produced deployed_robotics asset_cost us_receipts export_receipts total_receipts "
              "annual_service field_onboarding fixed_opex asset_cash clearance_capex ending_working_capital startup_cash annual_cash cumulative_cash "
              "discounted_npv peak_cash_draw").split()
    return {"year":year,**dict.fromkeys(fields,0)}


def sales_plan(offer,case,case_label):
    projected={**case,"new_account_multiplier":case["demand"]}
    active_target=offer["high_target"] if case_label=="high" else None
    return plan_account_sales(offer,projected,TARGET_YEAR-offer["first"]+1,active_target=active_target,
                              robotics_delay=case_label=="robotics_delay")


def size_high(offer, case, plan, schedule, carts):
    """Find a request multiplier that yields the chosen installed count after constraints."""
    target=offer["high_target"]
    start=offer["first"]

    def run(scale):
        scaled=[[ceil(n*scale) for n in region] for region in plan]
        return list(ledger(EXACT,offer,case,scaled,schedule,carts))

    lo,hi=0,2
    attainable=run(hi)[TARGET_YEAR-start]["us_active"]
    if attainable<target:
        raise ValueError(f"High target {target} exceeds modeled attainable adoption {attainable}.")
    for _ in range(27):
        scale=(lo+hi)/2
        if run(scale)[TARGET_YEAR-start]["us_active"]<target:
            lo=scale
        else:
            hi=scale
    return run(hi)


def finance():
    e020={}
    for r in upstream("annual.csv"):
        if r["offer"]=="five_second_compact":
            e020.setdefault(r["case"],{})[int(r["year"])]=tuple(
                int(r[k]) for k in ("us_ready_at_season_start","us_expected_repeat_users","foreign_installed_end"))
    annual,extra,summary,markets=[],[],[],[]
    carts={}
    for name,offer in INPUT["offers"].items():
        markets.append({"offer":name,"buying_unit":offer["unit"],"us_tam_unit_estimate":offer["us_tam"],"us_sam_unit_estimate":offer["us_sam"],
                        "export_sam_unit_estimate":offer["export_sam"],"central_annual_fee":offer["annual_us_fee"],
                        "mechanical_us_sam_at_fee":offer["us_sam"]*offer["annual_us_fee"],
                        "pre_learning_asset_component_cost":offer["initial_hardware"],"base_cost_floor":offer["hardware_floor"],
                        "central_pre_robot_service":offer["annual_service"],"installation_cost_per_new_account":offer["field_onboarding"]})
        for label,case in INPUT["cases"].items():
            if label=="late_exact" and name!=EXACT:
                continue
            plan=sales_plan(offer,case,label)
            parent,cart_accounts=(None,None)
            if name==EXACT:
                parent=e020[case["parent"]]
                cart_accounts=carts["high" if label=="late_exact" else label]
            if name==EXACT and label=="high":
                rows=size_high(offer,case,plan,parent,cart_accounts)
            else:
                rows=list(ledger(name,offer,case,plan,parent,cart_accounts))
            if name=="household_cart":
                carts[label]={r["year"]:(r["us_active"],r["export_active"]) for r in rows}
            for r in rows:
                annual.append({"offer":name,"case":label,**{k:r[k] for k in zero_year(r["year"])}})
                if name==EXACT:
                    _,sources=cart_and_parent_limits(parent,cart_accounts,offer,r["year"])
                    extra.append({"case":label,"year":r["year"],"parent_case":case["parent"],**sources,
                                  "us_admitted":r["us_new"],"export_admitted":r["export_new"],
                                  "us_active":r["us_active"],"export_active":r["export_active"]})
            select=rows[TARGET_YEAR-offer["first"]]
            last=rows[-1]
            summary.append({
                "offer":name,"case":label,"us_accounts_2036":select["us_active"],"export_accounts_2036":select["export_active"],
                "us_new_2036":select["us_new"],"global_assets_produced_in_2036":select["year_new_assets"]+select["year_replacement_assets"],
                "global_receipts_2036":select["total_receipts"],
                "operating_cash_cost_2036":sum(select[k] for k in ("annual_service","field_onboarding","fixed_opex","asset_cash","clearance_capex")),
                "before_debt_and_tax_2036":select["annual_cash"],"startup_cash":select["startup_cash"],
                "peak_cash_draw":last["peak_cash_draw"],"discounted_npv_end":last["discounted_npv"],
                "first_positive_cumulative_cash":next((r["year"] for r in rows if r["cumulative_cash"]>0),""),
                "high_case_target":offer["high_target"] if label=="high" else "",
            })
    return {"annual":annual,"exact_capacity":extra,"summary":summary,"market":markets}


def route_sizing():
    for plan,speed,overhead,elevator in (
        ("ordinary_clear_cart",.6,10,0),("staged_fast_cart",.75,5,0),("staged_restricted_flight",.95,7,0),
        ("ordinary_cart_elevator_wait",.6,10,24),("slow_occupied_cart",.4,12,0),
    ):
        for distance in (5,15,35):
            ready=distance/speed+overhead+elevator
            yield {"plan":plan,"route_m":distance,"average_motion_m_s":speed,"fixed_readiness_s":overhead,"additional_wait_s":elevator,
                   "elapsed_s":round(ready,3),"length_at_15_seconds_m":round(max(0,15-overhead-elevator)*speed,3),
                   "within_15_s":distance>=5 and ready<=15,"within_90_s":distance>=5 and ready<=90}


def queues():
    """Compare peak contention using a simple Erlang C station, not a safety or uptime claim."""
    for assets in (1,2,3):
        for arrivals in (3,9,15,26):
            service_rate=3600/150
            offered=arrivals/service_rate
            utilization=offered/assets
            if utilization>=1:
                yield {"assets":assets,"arrivals_per_hour":arrivals,"utilization":round(utilization,4),
                       "probability_any_queue":"","mean_wait_s":"","probability_wait_leq_20_s":"","stable":False}
                continue
            term=offered**assets/(factorial(assets)*(1-utilization))
            q=term/(term+sum(offered**i/factorial(i) for i in range(assets)))
            net=assets*service_rate-arrivals
            yield {"assets":assets,"arrivals_per_hour":arrivals,"utilization":round(utilization,4),"probability_any_queue":round(q,6),
                   "mean_wait_s":round(3600*q/net,3),"probability_wait_leq_20_s":round(1-q*exp(-net*20/3600),6),"stable":True}


def ops_comparators():
    for mode,seconds,watts,retrieval_min,per_year,offer,assumed_success in (
        ("cart",150,20,.35,18000,"venue_cart",.92),
        ("air",50,90,.8,7200,"guarded_air",.90),
        ("stocked_dock",0,0,.63,4200,"reachable_dock",.95),
        ("attendant",0,0,3.5,8400,"reachable_dock",.94),
    ):
        a=INPUT["offers"][offer]
        cost=per_year*retrieval_min/60*24.50+a["annual_us_fee"]
        yield {"mode":mode,"annual_original_requests":per_year,"assumed_success":assumed_success,
               "drive_or_airborne_wh_per_round_trip":round(seconds*watts/3600,5),"onsite_worker_active_min_per_original":retrieval_min,
               "onsite_loaded_hourly_cost":24.50,"annual_service_fee":a["annual_us_fee"],
               "buyer_delivery_cost_per_assumed_success":round(cost/(per_year*assumed_success),2),
               "annual_buyer_site_cash":round(cost,2)}


def buyer_break_even():
    """Matched-volume annual cost against an attended venue, holding service quality equal."""
    cart_fee=INPUT["offers"]["venue_cart"]["annual_us_fee"]
    attended_fee=INPUT["offers"]["reachable_dock"]["annual_us_fee"]
    for loaded_wage in (20,24.50,32):
        for worker_minutes in (2.5,3.5,5):
            saving=(worker_minutes-.35)*loaded_wage/60
            yield {"loaded_wage_per_hour":loaded_wage,"staff_minutes_per_request":worker_minutes,
                   "cart_staff_minutes_per_request":.35,"dollars_saved_per_request":round(saving,4),
                   "first_cart_lower_cost_annual_requests":floor((cart_fee-attended_fee)/saving)+1}


def worlds():
    for name,p,lo,hi in (
        ("cart",86.70,58.05,97.29),("guarded_air",23.44,7.62,61.16),("both",21.89,5.42,60.49),
        ("either",88.25,60.25,97.96),("all_four",32.74,8.78,72.43),("rapid",41.44,15.38,71.87),
        ("same_exact_device",1.74,.02,23.75),("ordered_comparator",10.81,1.95,31.69),
    ):
        yield {"source_event":name,"central_percent":p,"scenario_low_percent":lo,"scenario_high_percent":hi}


def main():
    tables=qualification(*qualification_inputs())
    tables.update(finance(), route_sizing=list(route_sizing()), queues=list(queues()),
                  buyer_ops=list(ops_comparators()), buyer_break_even=list(buyer_break_even()), worlds=list(worlds()))
    for name,rows in tables.items():
        write_rows(OUT/f"{name}.csv",rows)


if __name__=="__main__":
    main()
