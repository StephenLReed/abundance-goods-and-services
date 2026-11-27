"""Replay banana grade availability, payload and specialty delivery economics."""

from csv import DictReader
from itertools import product
from math import floor, radians, sin
from pathlib import Path
import sys

from acceptance import Cycle, Distribution, Fruit, PeelVenue, recurring, spiral

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP=(.018,.044,.08,.146,.244,.38,.57,.77,1,1.16)


def load(name):
    with (HERE/name).open(newline="") as stream:
        return [{k:v if k in {"case","offer","target_column"} else float(v) for k,v in r.items()}
                for r in DictReader(stream)]


def proof(cases):
    for p in cases:
        fruit=Fruit(p["curve_lower"],p["straight_lower"],True,16,p["sweet"],p["texture"],bool(p["has_seedless_grade"]))
        production=tuple(Cycle(site,season,100,12,int(p["lot_full_grade_count"])-(site=="west"),True)
                         for site in ("east","west") for season in ("first","second"))
        distribution=Distribution(int(p["distributors"]),int(p["us_specialty_places"]),int(p["us_markets"]),int(p["grocery_count"]),
                                  int(p["divisions"]),int(p["audited_whole_lower"]),(8,9),(p["period1"],p["period2"]),
                                  p["price_ratio"],True)
        routine=fruit.qualifies() and recurring(production)
        specialty=distribution.qualifies(routine)
        venues=tuple(PeelVenue(name,50,int(p["spiral_pass"])-(name=="west"),p["spiral_mass"],True)
                     for name in ("east","west"))
        yield dict(case=p["case"], single_22inch=fruit.qualifies(55.88), single_24inch=fruit.qualifies(),
                   straight_24inch=fruit.qualifies(straight=True), recurring_four_site_cycles=routine, specialty_sales=specialty,
                   general_grocery=distribution.qualifies(routine,grocery=True),
                   specialty_and_continuous_robot_strip=specialty and spiral(venues),
                   specialty_and_independent_biotech_provenance=specialty and bool(p["biotech_verified"]),
                   candidate_sales_observation_floor=distribution.screened_whole_sales_lower,
                   ordered_matched_cooked_alternative=not specialty and p["alternative_paid_places"]>=20
                   and p["alternative_markets"]>=3 and p["alternative_meal_cases"]>=10_000
                   and bool(p["alternative_traced_grade_and_matched_meal_verified"]))


def geometry():
    reference_length=32.13
    reference_mass=.33
    for length, angle in product((40,55.88,60.96,66),(45,90,115)):
        scale=length/reference_length
        theta=radians(angle)
        yield dict(outside_curve_cm=length, curvature_degrees_angle=angle,
                   illustrative_straight_span_cm=round(length*2*sin(theta/2)/theta,3),
                   matched_cross_section_kg=round(reference_mass*scale,3),
                   isometric_mass_kg=round(reference_mass*scale**3,3))


def logistics():
    for mass_grade, retention, edible in product((.02,.10,.30),(.7,.85,.92),(.55,.65,.75)):
        edible_kg=100_000*mass_grade*retention*edible
        yield dict(input_harvest_tonnes=100, full_grade_mass_share=mass_grade, retained_ship_fraction=retention, pulp_fraction=edible,
                   edible_grade_kg=round(edible_kg), cost_per_kg_with_grade_charged_90000=round(90000/edible_kg,2))


def distribution(cases):
    for p in cases:
        for variant in ("planned","staffed","downside"):
            cumulative=npv=-1_400_000
            peak=1_400_000
            previous_wc=0
            for year,r in enumerate(RAMP,2028):
                harvested_kg=p["harvest_tonnes"]*r*1000
                good_kg=harvested_kg*p["grade_mass_fraction"]*p["postharvest_retained"]*(.72 if variant=="downside" else 1)
                capacity=floor(good_kg/p["whole_kg"])
                cap=round(p["audited_whole_lower"]*r*(.84 if variant=="downside" else 1))
                sale=min(capacity,cap)
                alt=round(p["alternative_meal_cases"]*r)
                revenue=sale*p["wholesale_per_qualifier"]*(.85 if variant=="downside" else 1)+alt*2.8
                robotic=p["case"]=="high" and year >= (2034 if variant=="planned" else 2037)
                wholesale_cultivar_cost=harvested_kg*(.47 if robotic else .59)
                quality_cost=sale*(1.3 if robotic else 1.8)
                direct=(wholesale_cultivar_cost+quality_cost+alt*1.63)*(1.15 if variant=="downside" else 1)
                fixed=372_000*1.021**(year-2028)
                wc=.095*revenue
                flow=revenue-direct-fixed-.04*revenue-(wc-previous_wc)
                previous_wc=wc
                cumulative+=flow
                npv+=flow/1.12**(year-2027)
                peak=max(peak,-cumulative)
                yield dict(case=p["case"],variant=variant,year=year,scheduled_wholesale_whole_sales=sale,
                           smaller_cooked_substitute_portions=alt,mass_eligible_whole_sales_capacity=capacity,
                           saleable_pulp_kg=round(sale*p["whole_kg"]*p["edible_fraction"]),
                           sales=round(revenue),unit_and_growing_cash=round(direct),fixed=round(fixed),cash_flow=round(flow),
                           npv=round(npv),peak_financing=round(peak))


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    for name, rows in (("qualification",proof(cases)),("geometry",geometry()),("grade_value",logistics()),("whole_wholesale_cash",distribution(cases))):
        write_rows(out/f"{name}.csv",list(rows))
    opportunities=[
        dict(channel="exact_whole_fruit",eligible_us_units=430_000,eligible_foreign_units=930_000,
             assumed_per_unit=7.2,us_tam=3_096_000,global_tam=round((430_000+.90*930_000)*7.2)),
        dict(channel="matched_cooked_portion",eligible_us_units=9_600_000,eligible_foreign_units=21_400_000,
             assumed_per_unit=2.8,us_tam=26_880_000,global_tam=round((9_600_000+.90*21_400_000)*2.8)),
    ]
    write_rows(out/"channel_tam.csv",opportunities)
    replay_annual_service_offers(load("offers.csv"),cases,out)
