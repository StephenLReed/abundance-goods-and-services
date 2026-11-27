"""Replay distinct linked-service operations, protected sporting roles and separate robot circuits."""

from csv import DictReader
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


SCENARIOS=(
    ("base_selective","base",1,1.1,2045,0),
    ("central_linked_coaching_and_calls","central",1,1,2035,0),
    ("depicted_high_same_event","high",1,1,2033,0),
    ("high_staffed_physical","high",1,1.19,2045,0),
    ("high_vendor_and_permission_loss","high",.88,1.13,2035,.25),
    ("central_linkage_downtime","central",.91,1.18,2045,.35),
)
COMBINATION={"tennis","baseball","basketball"}, {"ncaa","ordinary_adult"}


def operating(rows):
    for p in rows:
        for case,branch,prices,cost,auto,loss in SCENARIOS:
            cum=pv=peak=old_sites=old_wc=0
            for year in range(START,2039):
                age=max(0,year-2028)
                ramp=RAMP[age-1] if age else 0
                sites=round(p[f"{branch}_sites"]*ramp)
                originals=sites*p["expected_original_fixtures_per_site"]
                joint=p[f"{branch}_joint"]*(1-loss)
                paired=round(originals*joint)
                human=p["high_human"] if branch=="high" else p["central_human"]
                play=1-(.05+loss*.05)
                prep=round(p["prelaunch_budget"]/2) if year<2029 else 0
                install=round((max(0,sites-old_sites)+.06*old_sites)*p["installation_cash"]*cost*(.92 if year>=auto else 1))
                staff=round(cost*(sites*p["field_cost_per_site"]*(.95 if year>=auto else 1)+originals*27+paired*11))
                overhead=round(p["league_opex"]*(.38+.62*ramp)) if age else 0
                receipts=round(prices*(sites*p["annual_seat_fee"]+paired*p["paid_joint_event_fee"]))
                outlay=prep+install+staff+overhead
                wc=round(.07*receipts)
                free=receipts-outlay-(wc-old_wc)
                cum+=free
                pv+=free/(1+RATE)**(year-START)
                peak=max(peak,-cum)
                old_sites,old_wc=sites,wc
                yield dict(case=case,sport=p["family"],tier=p["tier"],year=year,operating_year=age,operating_sites=sites,
                           original_fixtures=originals,modeled_paid_both_at_same_event=paired,planned_joint_original=round(joint,6),
                           estimated_player_exposure_verified_human=human,retained_scheduled_exposure=round(play,6),
                           target_twenty_percent=bool(originals>=100 and sites>=8 and joint>=.20 and human>=.995 and play>=.75),
                           eligible_fixture_terms_share_sensitivity=.96 if branch=="high" else .87,
                           target_half_each_with_comparable_terms=bool(originals>=100 and sites>=8 and branch=="high" and joint*.96>=.5
                                                                     and human>=.995 and play>=.75),
                           contract_receipts=receipts,local_installation_and_replacement=install,field_and_match_operations=staff,
                           network_scope_and_reviews=overhead,predeployment=prep,expense=outlay,working_cash=wc,free_cash=free,
                           cumulative_cash=cum,discounted_cash=round(pv),site_group_peak_cash=peak)


def programme(rows):
    for case,*_ in SCENARIOS:
        for year in range(START,2039):
            matches=[r for r in rows if r["case"]==case and r["year"]==year]
            subset=[r for r in matches if r["sport"] in COMBINATION[0] and r["tier"] in COMBINATION[1]]
            yield dict(case=case,year=year,operating_year=max(0,year-2028),venue_cell_positions=sum(r["operating_sites"] for r in matches),
                       original_paid_fixture_scope=sum(r["original_fixtures"] for r in matches),
                       same_event_qualified_count_target=sum(r["modeled_paid_both_at_same_event"] for r in matches),
                       minimum_same_event_on_frozen_six=min(r["planned_joint_original"] for r in subset),
                       frozen_six_point_targets=all(r["target_twenty_percent"] for r in subset),
                       all_twelve_half_point_targets=all(r["target_half_each_with_comparable_terms"] for r in matches),
                       receipts=sum(r["contract_receipts"] for r in matches),expense=sum(r["expense"] for r in matches),
                       free_cash=sum(r["free_cash"] for r in matches),discounted_cash=sum(r["discounted_cash"] for r in matches),
                       sum_financed_peaks=sum(r["site_group_peak_cash"] for r in matches))


def separate_robots(inputs):
    for p in inputs:
        cum=pv=peak=0
        for year in range(START,2040):
            age=max(0,year-2029)
            ramp=(.18,.35,.55,.70,.85,1,1,1.03,1.07,1.10)[age-1] if age else 0
            circuits=round(p["target_independent_circuits"]*ramp)
            event_dates=p["dates_per_circuit"] if circuits else 0
            admissions=circuits*event_dates*p["admissions_per_date"]
            views=circuits*p["viewer_hours_per_circuit"]
            revenue=circuits*p["rights_and_sponsor_per_circuit"]+admissions*p["ticket_usd"]
            equip=round(circuits*event_dates*p["physical_and_field_per_date"]*(.92 if year>=p["qualified_automation_year"] else 1))
            venues=circuits*event_dates*p["venue_and_broadcast_per_date"]
            annual=p["full_time_central"] if circuits else 0
            startup=round(p["ramp_capital"]/3) if year<2030 else 0
            costs=equip+venues+annual+startup
            free=revenue-costs
            cum+=free
            pv+=free/(1+RATE)**(year-START)
            peak=max(peak,-cum)
            yield dict(case=p["case"],year=year,operating_year=age,independent_circuits=circuits,
                       standings_dates_each=event_dates,paid_admissions_all=admissions,us_viewer_hours=views,
                       annual_audience_and_schedule_targets=bool(circuits>=2 and event_dates>=6 and p["team_retention"]>=.5 and (
                           event_dates*p["admissions_per_date"]>=1000 or p["viewer_hours_per_circuit"]>=10000)),
                       receipts=revenue,production_and_field_staff=equip,venue_and_broadcast=venues,central_annual_admin=annual,
                       startup=startup,expense=costs,free_cash=free,discounted_cash=round(pv),peak_financing=peak)


def direct_market(rows):
    for p in rows:
        us,other,fee=p["us_eligible_positions"],p["foreign_eligible_positions"],p["annual_seat_fee"]
        yield dict(sport=p["family"],tier=p["tier"],modeled_addressable_US=us,modeled_addressable_world=us+other,
                   us_annual_TAM=us*fee,global_annual_TAM=round((us+other*.81)*fee))


def forecast():
    for tag,human,main,half,robot,substitute,alt in (
        ("low",.983,.12784,.02274,.31943,.00290,.76126),
        ("central",.99060,.43084,.17578,.59963,.00236,.51513),
        ("high",.98426,.81195,.57654,.85855,.00975,.16465),
    ):
        yield dict(approved_case=tag,human_primacy=human,same_fixture_pair=main,all_cells_half=half,
                   autonomous_standings_subleague=robot,mainstream_material_substitution=substitute,ordered_selective=alt)


def main():
    inputs=load("cells.csv")
    robot=list(separate_robots(load("robot_circuits.csv")))
    host=list(operating(inputs))
    total=list(programme(host))
    offers=load("offers.csv")
    sales=list(commercial(offers))
    result=dict(markets=list(market(offers)),direct_markets=list(direct_market(inputs)),
                sport_cells=host,cell_2036=[r for r in host if r["year"]==TARGET],programme_cash=total,
                programme_2036=[r for r in total if r["year"]==TARGET],
                programme_year_10=[r for r in total if r["operating_year"]==YEARS],
                separate_robot_circuits=robot,robot_2036=[r for r in robot if r["year"]==TARGET],
                robot_year_10=[r for r in robot if r["operating_year"]==YEARS],
                commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                independence_sensitivity=list(engineering.overlap()),player_frame=list(engineering.player_exposure()),
                viewing_and_return=list(engineering.audiences()),approved_forecast=list(forecast()))
    for filename,rows in result.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
