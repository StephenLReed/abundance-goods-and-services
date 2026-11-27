"""Replay separate surf and trail cash and qualifying two-season inventory plans."""

from csv import DictReader
from math import ceil
from pathlib import Path
import sys

import engineering

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START, TARGET, YEARS, RATE = 2027, 2036, 10, .12
RAMP = (.016,.042,.085,.14,.26,.45,.75,1.,1.025,1.05)
CASES = (("base","base",.16,.92,1.11,1,False),("central","central",.115,1,1,1,False),
         ("adjacent_high","high",.09,1,.97,1,False),("slow_buyers","central",.16,.94,1.11,.65,False),
         ("central_late_robotics","central",.115,1,1.04,1,True),
         ("adjacent_high_late_robotics","high",.09,1,1.03,1,True))


def read(key,raw):
    if key in {"case","offer","family","tier"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(file):
    with (HERE/file).open(newline="") as f:
        return [{k:read(k,v) for k,v in row.items()} for row in DictReader(f)]


def market(offers):
    for p in offers:
        us, ex, fee = p["us_buyers"], p["export_buyers"], p["annual_us_fee"]
        yield dict(offer=p["offer"],us_buyers=us,global_buyers=us+ex,us_tam=us*fee,
                   global_tam=round(fee*(us+ex*p["export_price_fraction"])))


def commercial(offers):
    for p in offers:
        term = dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,
                    working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in CASES:
            offer = {**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                     "fixed_opex_annual_growth":.025}
            case = dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us, ex = plan_account_sales(offer,case,YEARS)
            if late:
                share = 1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i] = round(us[i]*share),round(ex[i]*share)
            for result in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**result)


COMMISSION=(.06,.14,.28,.46,.69,1,1,1.035,1.07,1.12)


def scope(sites, old_sites, qualified, previous_ok, loss, baseline, sector):
    if not qualified or not previous_ok:
        return 0, -loss, False
    two_season_additions=min(sites,old_sites)
    net=two_season_additions-loss
    threshold=max(20,baseline) if sector=="surf" else max(150,ceil(baseline/4))
    return two_season_additions,net,net>=threshold


def surf(rows):
    for p in rows:
        cum=pv=peak=prior_sites=prior_wc=0
        prior_criteria=False
        for year in range(START,p["opening"]+YEARS):
            age=max(0,year-p["opening"]+1)
            ramp=COMMISSION[age-1] if age else 0
            sites=round(p["gross_qualifying_target"]*ramp)
            hosted_days=round(p["site_open_days"]*(1-p["common_outage_fraction"]))
            working_hours=p["plant_hours"]*(1-p["common_outage_fraction"])
            offered_slots=round(working_hours*p["bookable_slots_per_hour"])
            paid=round(offered_slots*p["occupancy"]*p["public_nonresort_slot_share"])
            mean=p["discounted_price"]*p["discounted_actual_purchase_share"]+p["premium_price"]*(1-p["discounted_actual_purchase_share"])
            match_criteria=(hosted_days>=100 and paid>=5000 and p["public_nonresort_slot_share"]>=.25)
            qualified,net,growth=scope(sites,prior_sites,match_criteria,prior_criteria,p["losses_hypothetical"],p["baseline_hypothetical"],"surf")
            growth=growth and p["states"]>=6 and p["divisions"]>=4
            price_extension=growth and p["ordinary_discount_offered_share"]>=.25 and p["discounted_price"]<=75 and (
                round(p["share_gross_sites_that_qualify_price"]*qualified)>=ceil(.6*qualified))
            labor_extension=(growth and p["eligible_labor_share"]>=.6 and max(p["hour_ratio"],p["real_cost_ratio"])<=.2)
            physical = .96 if year>=p["qualified_robotics"] and not p["staffed_install"] else 1
            startup=round(p["preopen_network_capital"]/(p["opening"]-START)) if year<p["opening"] else 0
            install=round((max(0,sites-prior_sites)+.021*prior_sites)*p["installed_unit_cost"]*physical)
            staff=sites*p["staff_cash_per_site"]
            plant=round(sites*(p["maintenance_per_site"]+p["water_cost_per_site"]
                               +working_hours*p["energy_kw"]*p["energy_tariff"]))
            network=round(p["network_overhead"]*(.35+.65*ramp)) if sites else 0
            package=round(sites*paid*mean)
            sponsors=sites*p["unit_sponsor"]
            revenue=package+sponsors
            outlay=startup+install+staff+plant+network
            wc=round(revenue*.065)
            free=revenue-outlay-(wc-prior_wc)
            cum+=free
            pv+=free/(1+RATE)**(year-START)
            peak=max(peak,-cum)
            prior_sites,prior_criteria,prior_wc=sites,match_criteria,wc
            yield dict(case=p["case"],year=year,operating_year=age,open_new_paid_sites=sites,
                       held_two_qualifying_years_target=qualified,rough_net_after_baseline_losses=net,
                       modeled_original_net_growth=growth,affordable_scope_target=price_extension,labor_scope_target=labor_extension,
                       per_site_working_dates=hosted_days,per_site_presented_slots=offered_slots,per_site_public_rider_admissions=paid,
                       ticket_receipts=package,contract_sponsorship=sponsors,revenue=revenue,startup=startup,capital_and_renewal=install,
                       retained_staff=staff,energy_water_and_maintenance=plant,network_overhead=network,total_outlay=outlay,
                       working_cash=wc,free_cash=free,cumulative_cash=cum,discounted_cash=round(pv),peak_capital=peak)


def trails(rows):
    for p in rows:
        cum=pv=peak=prior_sites=prior_wc=0
        prior_criteria=False
        for year in range(START,p["opening"]+YEARS):
            age=max(0,year-p["opening"]+1)
            ramp=COMMISSION[age-1] if age else 0
            sites=round(p["gross_target"]*ramp)
            upkeep=p["available_owned_route_day_fraction"]>=.9 and p["authorized_mean_new_miles"]*1.609344>=5
            qualified,net,growth=scope(sites,prior_sites,upkeep,prior_criteria,p["losses_hypothetical"],p["baseline_hypothetical"],"trails")
            miles=qualified*p["authorized_mean_new_miles"]*p["simultaneous_unique_share"]-p["losses_hypothetical"]*p["average_original_lost_miles"]
            growth=growth and p["states"]>=15 and miles>=500
            affordability=growth and p["public_per_use"]<=10 and round(p["share_gross_sites_affordable"]*qualified)>=ceil(.6*qualified)
            labor=growth and p["share_gross_capacity_qualified_labor"]>=.6 and max(p["hour_ratio"],p["real_cost_ratio"])<=.2
            unit_fee=round(p["public_per_use"]*p["annual_users_per_site"]*p["paid_share"]*sites)
            grant=sites*p["site_grant_fee"]
            receipts=unit_fee+grant
            pre=round(p["preopen_network_capital"]/(p["opening"]-START)) if year<p["opening"] else 0
            factor=.95 if year>=p["qualified_robotics"] else 1
            install=round((max(0,sites-prior_sites)+.031*prior_sites)*p["site_opening_capital"]*factor)
            recurring=round(sites*(p["authorized_mean_new_miles"]*p["upkeep_per_mile"]+p["field_monitoring_per_site"]))
            central=round(p["annual_network_opex"]*(.34+.66*ramp)) if sites else 0
            costs=pre+install+recurring+central
            wc=round(.055*receipts)
            free=receipts-costs-(wc-prior_wc)
            cum+=free
            pv+=free/(1+RATE)**(year-START)
            peak=max(peak,-cum)
            prior_sites,prior_criteria,prior_wc=sites,upkeep,wc
            yield dict(case=p["case"],year=year,operating_year=age,open_new_funded_sites=sites,
                       held_two_qualifying_years_target=qualified,rough_net_after_baseline_losses=net,
                       modeled_new_miles_after_dedup_and_baseline_losses=round(miles,4),
                       modeled_original_net_growth=growth,affordable_scope_target=affordability,labor_scope_target=labor,
                       paid_use_receipts=unit_fee,contract_grants=grant,revenue=receipts,startup=pre,capital_and_renewal=install,
                       operations_and_field=recurring,network_overhead=central,total_outlay=costs,working_cash=wc,
                       free_cash=free,cumulative_cash=cum,discounted_cash=round(pv),peak_capital=peak)


def direct_tam():
    for product,us,external,annual in (
        ("financed_traveling_wave_sites",185,470,5400000),("matched_managed_trail_systems",4800,13800,63000)
    ):
        yield dict(scope=product,modeled_elig_US=us,modeled_elig_world=us+external,US_annual_TAM=us*annual,
                   world_annual_TAM=round(annual*(us+.79*external)))


def approved():
    for tag,surf,trail,exact,affordable,labor,priority in (
        ("low",.175,.3254,.07434,.01162,.00707,.76751),
        ("central",.446,.594,.29718,.10881,.07815,.62718),
        ("high",.83490,.90250,.76353,.52217,.49645,.22339),
    ):
        yield dict(case=tag,surf=surf,trails=trail,both=exact,both_affordable=affordable,both_labor=labor,ordered_narrower=priority)


def main():
    offers=load("offers.csv")
    surf_rows=list(surf(load("surf.csv")))
    trail_rows=list(trails(load("trails.csv")))
    completed=list(commercial(offers))
    bounds={(r["case"],r["year"]):r for r in trail_rows}
    joint=[]
    for r in surf_rows:
        t=bounds.get((r["case"],r["year"]))
        if t:
            joint.append(dict(case=r["case"],year=r["year"],net_surf=r["rough_net_after_baseline_losses"],
                              net_trail=t["rough_net_after_baseline_losses"],
                              dual_growth=r["modeled_original_net_growth"] and t["modeled_original_net_growth"],
                              dual_affordability=r["affordable_scope_target"] and t["affordable_scope_target"],
                              dual_labor=r["labor_scope_target"] and t["labor_scope_target"]))
    result=dict(offer_markets=list(market(offers)),direct_markets=list(direct_tam()),
                surf_cash=surf_rows,surf_2036=[r for r in surf_rows if r["year"]==TARGET],
                surf_year_10=[r for r in surf_rows if r["operating_year"]==YEARS],
                trail_cash=trail_rows,trail_2036=[r for r in trail_rows if r["year"]==TARGET],
                trail_year_10=[r for r in trail_rows if r["operating_year"]==YEARS],
                joint_inventory=joint,commercial_cash=completed,
                commercial_2036=[r for r in completed if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in completed if r["operating_year"]==YEARS],
                surf_unit_economics=list(engineering.surf_unit_economics()),water_sensitivity=list(engineering.water_sensitivity()),
                trail_upkeep=list(engineering.route_upkeep()),approved_forecast=list(approved()))
    for filename,values in result.items():
        write_rows(HERE/"projections"/(filename+".csv"),values)


if __name__=="__main__":
    main()
