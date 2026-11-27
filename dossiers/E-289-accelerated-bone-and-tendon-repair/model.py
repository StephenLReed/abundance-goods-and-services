"""Replay injury outcomes, actual use and original-course economics in real 2026 dollars."""

from csv import DictReader
from math import ceil
from pathlib import Path
import sys

from acceptance import CLASSES, ClinicalEvidence, DurationContrast, Uptake, independent_clinical_gates, national_class

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

RAMP=(.037,.081,.143,.23,.35,.49,.65,.83,1,1.12)


def load(name):
    with (HERE/name).open(newline="") as handle:
        return [{key:(value if key in {"case","offer"} else float(value)) for key,value in row.items()}
                for row in DictReader(handle)]


def uptake(p,year,injury):
    offset=year-2028
    key="tibial" if injury=="tibial_shaft" else "achilles"
    eligible=round(p[key+"_eligible"])
    access=p[key+"_mix_reached"]
    accepted=round(eligible*min(1,RAMP[offset]*access)*p["use_if_available"]*p["completed_use"])
    biological=p["tibia_bio_gate"] if key=="tibial" else p["tendon_bio_gate"]
    physics=accepted if biological and year>=2034 else 0
    rehab=accepted if p["rehab_gate"] else 0
    return eligible,physics,rehab


def record(p,injury,name,route):
    bone=injury=="tibial_shaft"
    key="tibia" if bone else "achilles"
    anatomy=p["bio_effect_"+key] if route=="adjunct" else .04
    function=p["function_effect"]
    n=84 if bone else 168
    anatomy_row=DurationContrast(n,n*(1-anatomy),anatomy-.12)
    function_row=DurationContrast(n,n*(1-function),function-.10)
    return ClinicalEvidence(injury,name,(name+"-1",name+"-2",name+"-3"),
                            frozenset(f"{name}-id-{i}" for i in range(420)),True,True,14,True,True,
                            anatomy_row,function_row,p["serious_upper"],tuple((k,p["serious_upper"]+.003)
                            for k in ("reoperation","reinjury","nonunion")),route+"-v1")


def proof(cases):
    for p in cases:
        cls={}
        for injury in sorted(CLASSES):
            for route in ("adjunct","rehab"):
                records=tuple(record(p,injury,f"{injury}-{route}-{n}",route) for n in ("a","b"))
                clinical=independent_clinical_gates(records,injury,route=="adjunct")
                use=[]
                for year in (2035,2036):
                    eligible,anatomic,rehab=uptake(p,year,injury)
                    use.append(Uptake(injury,year,eligible,anatomic if route=="adjunct" else rehab,True))
                cls[route,injury]=clinical,national_class(use,injury)
        a=[cls["adjunct",injury] for injury in sorted(CLASSES)]
        r=[cls["rehab",injury] for injury in sorted(CLASSES)]
        dual=all(clinic and use for clinic,use in a)
        rehab=all(clinic and use for clinic,use in r)
        yield dict(case=p["case"],both_clinical_anatomy_and_function=all(clinic for clinic,use in a),
                   both_national_and_clinical=dual,rehab_both_paid=rehab,ordered_rehab=rehab and not dual,
                   ordered_one_class=sum(clinic and use for clinic,use in a)==1 and not rehab)


def adoption(cases):
    for p in cases:
        for year in range(2028,2038):
            for injury in sorted(CLASSES):
                e,a,r=uptake(p,year,injury)
                target=p["canon_targets_per_class"]
                yield dict(case=p["case"],year=year,injury=injury,originally_eligible=e,
                           biology_courses=a,rehab_courses=r,minimum_courses_15pct=ceil(.15*e),
                           needed_availability_for_high=target/(e*p["use_if_available"]*p["completed_use"]),
                           extra_image_or_exam_hours=round(a*5*.42),rehab_contact_hours=round(r*3.5))


def sellers(cases,offers):
    scenarios=(("base","base",1,1,False),("central","central",1,1,False),("depicted_high","high",1,1,False),
               ("central_slow","central",.67,1.1,False),("central_staffed","central",.87,1.06,True))
    inputs={p["case"]:p for p in cases}
    for offer in offers:
        path=offer["offer"]
        for label,case,demand,cost,staffed in scenarios:
            peak=offer["initial_capex"]
            cash=-peak
            npv=cash
            prior_wc=0
            for year in range(2028,2038):
                counts=[uptake(inputs[case],year,injury) for injury in CLASSES]
                indices=1 if path.startswith("injury_specific") else 2
                total_available=sum(row[indices] for row in counts)
                if path.startswith("independent"):
                    total_available=sum(row[0] for row in counts)*RAMP[year-2028]*.66
                if path.startswith("guided"):
                    # Earlier staffed and evidence-building rehab reaches some cases independently of qualification.
                    total_available=max(total_available,sum(row[0] for row in counts)*RAMP[year-2028]*.18)
                units=round(total_available*offer["us_market_capture"]*offer[case+"_scale"]*demand)
                export=round(units*offer["export_flow_fraction"]) if year>=offer["first_export_year"] else 0
                unit_cost=offer["direct_cost"]*cost
                if staffed and year>=2033:
                    unit_cost*=1+offer["robot_handling_share"]
                revenue=offer["us_net_price"]*(units+offer["export_price_fraction"]*export)
                direct=unit_cost*(units+export)
                fixed=offer["fixed_opex"]*1.025**(year-2028)
                capital=offer["capex_per_course"]*(units+export)
                wc=.085*revenue
                flow=revenue-direct-fixed-capital-(wc-prior_wc)
                prior_wc=wc
                cash+=flow
                peak=max(peak,-cash)
                npv+=flow/1.12**(year-2027)
                yield dict(offer=path,case=label,year=year,us_new_courses=units,export_new_courses=export,
                           revenue=round(revenue),variable_cost=round(direct),opex=round(fixed),
                           ongoing_capex=round(capital),cash=round(flow),peak_funding=round(peak),npv=round(npv))


def market(offers):
    for p in offers:
        yield dict(offer=p["offer"],us_courses=round(p["us_tam_courses"]),
                   global_courses=round(p["us_tam_courses"]+p["export_tam_courses"]),
                   us_tam=round(p["us_tam_courses"]*p["us_net_price"]),
                   global_tam=round((p["us_tam_courses"]+p["export_price_fraction"]*p["export_tam_courses"])
                                    *p["us_net_price"]))


def harm_resources():
    for adverse_rate in (.025,.055,.10):
        effective=ceil(2*adverse_rate*(1-adverse_rate)*(1.6448536+1.2815516)**2/.02**2)
        original=ceil(effective/.85)
        people=original*8
        yield dict(assumed_control_risk=adverse_rate,minimum_per_arm_single_equal_risk_comparison=effective,
                   recruits_per_arm_at_15pct_attrition=original,four_independent_study_total=people,
                   field_budget_at_3900_per_subject_plus_12m=12000000+3900*people)


def official():
    return [dict(source="low",clinical="",clinical_and_national=.0204,ordered_rehab=.5470,ordered_one_class=.0474),
            dict(source="central",clinical=.1914,clinical_and_national=.1263,ordered_rehab=.6640,ordered_one_class=.1363),
            dict(source="high",clinical="",clinical_and_national=.3922,ordered_rehab=.6640,ordered_one_class=.1848)]


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    cash=list(sellers(cases,offers))
    reports=dict(qualification=list(proof(cases)),adoption=list(adoption(cases)),harm_resources=list(harm_resources()),
                 approved_forecast=official(),market=list(market(offers)),commercial_cash=cash,
                 commercial_2036=[v for v in cash if v["year"]==2036],
                 commercial_year_10=[v for v in cash if v["year"]==2037])
    for name,values in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),values)


if __name__=="__main__":
    main()
