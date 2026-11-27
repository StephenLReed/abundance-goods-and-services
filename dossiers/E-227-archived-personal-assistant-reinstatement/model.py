"""Replay funded legacy archive recovery and independent commercial scope."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.06,.12,.20,.34,.47,.64,.79,.91,1,1.08)
from engineering import retrieval, audit_effort
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


def commercial(offers):
    for p in offers:
        term=dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in SCENARIOS:
            offer={**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                   "fixed_opex_annual_growth":.025}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us,ex=plan_account_sales(offer,case,YEARS)
            if late:
                share=1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i]=round(us[i]*share),round(ex[i]*share)
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**row)


def markets(offers):
    for p in offers:
        us,ex,price=p["us_buyers"],p["export_buyers"],p["annual_us_fee"]
        yield dict(offer=p["offer"],assumed_us_buyers=us,assumed_global_buyers=us+ex,annual_us_TAM=us*price,
                   annual_global_TAM=round((us+ex*p["export_price_fraction"])*price))


def programmes(inputs):
    for p in inputs:
        wc=0
        cash=-p["initial_investment"]
        npv=cash
        peak=-cash
        for age,scale in enumerate(RAMP,1):
            y=2027+age
            pool=round(p["us_independent_archive_candidates_2036"]*scale)
            allowed=round(p["authorized_2014_candidates_2036"]*scale)
            verified=round(p["verified_historic_role_state"]*scale)
            useful=round(p["currently_recalled_and_usable"]*scale)
            operational_2014=round(p["exact_validated_2014_cases"]*scale) if y==2036 else 0
            original_runtime=min(operational_2014,p["active_old_runtime_verified"])
            qualified_records=round(p["records_only_observed"]*scale)
            authorized_practical_paid=max(allowed,round(pool*.28))
            evaluated=pool*p["staff_hours_per_open_candidate"]
            labor=round(evaluated*p["staff_rate"]*(.96 if y>=p["physical_qualification_year"] else 1))
            maintenance=round(p["platform_run"]*(.55+.45*scale))
            primary_audit=allowed*p["annual_per_candidate_audit"]
            deep=max(0,verified)*p["annual_per_candidate_audit"]*2
            associated_capital=round(1400*allowed+530*pool)
            spend=round(labor+maintenance+primary_audit+deep+associated_capital)
            public=round(p["annual_public_funding"]*min(1,.52+.48*scale))
            grant=round(p["annual_sponsor_funding"]*min(1,.33+.67*scale))
            payments=authorized_practical_paid*p["per_candidate_contract_assurance"]
            receipts=public+grant+payments
            next_wc=round(spend*.07)
            net=receipts-spend-(next_wc-wc)
            cash+=net
            npv+=net/(1+RATE)**age
            peak=max(peak,-cash)
            wc=next_wc
            yield dict(case=p["case"],calendar_year=y,operating_year=age,candidate_archives_assessed=pool,
                       independently_authorized_2014_planning=allowed,operative_lineage_available=verified,
                       useful_recall_candidates=useful,actual_qualifying_2036_same_service=operational_2014,
                       active_historical_runtime=original_runtime,records_only_candidates=qualified_records,
                       relaxed_15yr_target=round(p["relaxed_15yr_verifiable"]*scale) if y==2036 else 0,
                       independent_review_hours=evaluated,direct_staff_cash=labor,platform_and_secure_reserve=maintenance,
                       scope_and_deep_independent_proofs=primary_audit+deep,recovery_equipment_support=associated_capital,
                       annual_outlay=spend,public_funding=public,sponsor_programme_funding=grant,independent_assurance_contracts=payments,
                       total_receipts=receipts,working_cash=wc,net_cash=net,cumulative_cash=cash,npv=round(npv),peak_funding=peak)


def forecast():
    rows=(("constrained",.3332,.109956,.0637745,.0354025,.0028322,.1511542,.1667666),
          ("central",.5832,.303264,.227448,.1694397,.0288047,.3853853,.3144579),
          ("favorable",.8004,.608304,.5413906,.475904,.1713254,.6960243,.2888015))
    for case,authorized,lineage,recall,full,runtime,relaxed,records in rows:
        yield dict(case=case,authorized_archive=authorized,operative_lineage=lineage,useful_recall=recall,
                   exact_2014_reinstatement=full,legacy_runtime=runtime,relaxed_15yrs=relaxed,ordered_records_only=records)


def main():
    offers=load("offers.csv")
    adjacent=list(commercial(offers))
    funded=list(programmes(load("programmes.csv")))
    outputs=dict(programme_cash=funded,programmes_2036=[r for r in funded if r["calendar_year"]==TARGET],
                 programme_year_10=[r for r in funded if r["operating_year"]==YEARS],adjacent_cash=adjacent,
                 adjacent_2036=[r for r in adjacent if r["calendar_year"]==TARGET],
                 adjacent_year_10=[r for r in adjacent if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 artifact_retrieval=list(retrieval()),processing_effort=list(audit_effort()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
