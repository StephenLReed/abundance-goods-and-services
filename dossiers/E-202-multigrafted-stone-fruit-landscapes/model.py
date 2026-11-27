"""Replay original tree survival, climate diversity and wholesale and regional costs."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import CropYear, Landscape, Reach, RetailChannel, SharedWindow, Site, Tree, broad, ordinary_landscapes, retail, ripe_window, short_windows, sustained

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP=(.035,.08,.145,.238,.34,.48,.63,.80,1,1.15)


def load(name):
    with (HERE/name).open(newline="") as stream:
        return [{k:v if k in {"case","offer","target_column"} else float(v) for k,v in r.items()}
                for r in DictReader(stream)]


def plant(key,fruit):
    return Tree(key,True,tuple(CropYear(year,(3,4,5) if fruit else (3,0,3),True) for year in (2035,2036)))


def proof(cases):
    for p in cases:
        branches=retail(tuple(RetailChannel(str(i),int(p[f"{name}_nursery_sales"]),True)
                              for i,name in enumerate(("first","second"))))
        specimen=plant("original-observed",bool(p["documented_single"]))
        same_tree=branches and any(y.passes() for y in specimen.years)
        sites=tuple(Site(str(i),str(i%3),tuple(plant(f"{i}-{k}",k<p["per_site_two_season_pass"])
                    for k in range(10)),True) for i in range(4))
        production=same_tree and sustained(sites)
        sites_in_use=tuple(Landscape(str(i),str(i%3),str(i%2),tuple(
                           plant(f"p-{i}-t-{k}",k==0 and i<p["retained_landscape_properties"]) for k in range(2)),True)
                           for i in range(60))
        ordinary=production and ordinary_landscapes(sites_in_use)
        use=tuple(Reach(str(i),625,p[f"reach_lower{i}"],True) for i in (1,2,3))
        common_windows=((142,165),(156,170),(161,179))
        timed=tuple(SharedWindow(str(site),year,10,int(p["short_window_original_each_required_site"]))
                    for site in range(2) for year in (2035,2036))
        yield dict(case=p["case"], audited_retail=branches, same_tree_fruited=bool(same_tree),
                   sustained_two_years=production, ordinary_landscape_scope=ordinary,
                   each_region_broad_scope=ordinary and broad(use),
                   short_week_at_two_sites_both_seasons=production and ripe_window(common_windows) and
                   short_windows(timed),
                   ordered_small_tree_alternative=not (ordinary and broad(use)) and p["alternative_footprint_properties"]>=50 and
                   p["alternative_independent_regions"]>=3 and bool(p["alternative_documented_matched_crops_costs_and_canopy"]),
                   modeled_original_qualifying_properties=round(p["eligible_us_properties"]*p["original_standing_share_2036"]))


def estate():
    for common, probability, care_hours in product((.60,.80,.92),(.45,.65,.80),(.5,.8,1.3)):
        independent=common*.92*.85*.76
        yield dict(shared_site_year_viability=common, conditional_independent_joined=round(independent,5),
                   lower_arbitrary_branch_dependence=round(common*max(0,.92+.85+.76-2),5),
                   upper_arbitrary_branch_dependence=round(common*.76,5),
                   expected_original_producing_share=probability, technician_hours_per_original=care_hours,
                   assigned_cost_per_producing_original=round((92+care_hours*40)/probability,2))


def nursery(cases):
    for p in cases:
        for variant in ("planned","staffed","downside"):
            initial=6_100_000
            cash=npv=-initial
            peak=initial
            wc_prior=0
            for year,ramp in enumerate(RAMP,2028):
                volume=round(p["tree_shipments_2036"]*ramp*(.68 if variant=="downside" else 1))
                sold=round(volume*(.83 if variant=="downside" else .93))
                wholesale=104*(.91 if variant=="downside" else 1)
                robotics=p["case"]=="high" and year>=(2034 if variant=="planned" else 2037)
                foregone_and_stock_cash=volume*(52 if robotics else 60)*(1.15 if variant=="downside" else 1)
                transport=sold*14
                revenue=wholesale*sold
                overhead=800_000*1.02**(year-2028)
                wc=revenue*.17
                current=revenue-foregone_and_stock_cash-transport-overhead-.05*revenue-(wc-wc_prior)
                wc_prior=wc
                cash+=current
                npv+=current/1.12**(year-2027)
                peak=max(peak,-cash)
                yield dict(case=p["case"],case_timing=variant,year=year,trees_started_for_orders=volume,stock_accepted=sold,
                           sale=round(revenue),direct_cost=round(foregone_and_stock_cash+transport), fixed=round(overhead),
                           cash=round(current),npv=round(npv),peak_cash=round(peak),
                           us_tam_550k_trees=57_200_000,world_tam_1670k_discounted=162_032_000)


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"qualification.csv",list(proof(cases)))
    write_rows(out/"survival_and_cost.csv",list(estate()))
    write_rows(out/"nursery_cash.csv",list(nursery(cases)))
    replay_annual_service_offers(load("offers.csv"),cases,out)
