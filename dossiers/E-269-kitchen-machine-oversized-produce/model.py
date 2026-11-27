"""Replay ripeness, preparation fidelity and venue economics."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import Attempt, Venue, qualifies

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import replay_annual_service_offers,write_rows


def load(name):
    with (HERE/name).open(newline="") as stream:
        return [{k:v if k in {"case","offer","target_column"} else float(v) for k,v in r.items()}
                for r in DictReader(stream)]


def venue(p,ind,*, exact=False,general=False):
    key="successful_24inch" if exact else "successful_general_40cm" if general else "successful_40cm"
    target=int(p[key])-(ind==2)
    attempts=tuple(Attempt(f"{ind}-fruit-{i}",f"lot-{i%3}",61.2 if exact else 47.6,
                           exact and bool(p["exact_source_valid"]),True,2.85 if i<target else None,.974 if i<target else .71,
                           True,i<target,0,0,.012 if i<target else .035,True) for i in range(50))
    return Venue(f"owner-{ind}",f"installed-{ind}",attempts,50,True,True,general,5 if general else 1,int(p["paid_audited_weeks"]),True)


def proof(cases):
    for p in cases:
        ordinary=tuple(venue(p,i) for i in range(3))
        general=tuple(venue(p,i,general=True) for i in range(2))
        exact=tuple(venue(p,i,exact=True) for i in range(2))
        yield dict(case=p["case"], original_40cm_machine=qualifies(ordinary[:2]),
                   independently_general_purpose=qualifies(general,general=True),
                   independent_paid_deployment=qualifies(ordinary,paid=True), same_exact_24inch=qualifies(exact,exact=True),
                   modeled_processed_exact_fruit=int(p["exact_throughput_all_outlets"]),
                   modeled_possible_large_fruit=int(p["host_ordinary_kitchens"]*p["yearly_large_fruit_per_outlet"]))


def mechanics():
    for mass,arm in product((.63,1.05,2.25),(.08,.305)):
        yield dict(mass_kg=mass,effective_horizontal_lever_m=arm,static_moment_nm=round(9.81*mass*arm,3))


def site_economics():
    for volume,cycle,pass_rate in product((350,1250,4190,7800),(2.8,4.5,5),(.86,.92,.97)):
        staffed=volume*4.2/60*29
        unattended=volume*(.65/60*29+.30)
        recourse=volume*(1-pass_rate)*3.7
        fixed=5900
        savings=staffed-unattended-recourse
        yield dict(annual_attempts=volume,elapsed_minutes=cycle,expected_safe_yield=pass_rate,
                   ideal_capacity_attempts_per_hour=round(60/cycle,2),
                   accepted_pulp_batches=round(volume*pass_rate),staffed_manual_cash=round(staffed),
                   machine_variable_cash=round(unattended+recourse),annual_lease=fixed,annual_savings_after_lease=round(savings-fixed),
                   implied_minimum_attempts_for_cash_payback=round(volume*fixed/savings) if savings>0 else "")


if __name__=="__main__":
    out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"projections"
    cases=load("cases.csv")
    write_rows(out/"qualification.csv",list(proof(cases)))
    write_rows(out/"weight_moment.csv",list(mechanics()))
    write_rows(out/"service_and_cost.csv",list(site_economics()))
    replay_annual_service_offers(load("offers.csv"),cases,out)
