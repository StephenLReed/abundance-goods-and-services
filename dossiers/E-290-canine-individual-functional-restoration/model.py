"""Size age-specific research independently of adjacent paid veterinary tools."""

from csv import DictReader
from pathlib import Path
import sys

import engineering

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

START,TARGET,YEARS=2027,2036,10
TERM=dict(first_year=START,operating_years=YEARS,discount_rate=.12,working_capital_fraction_of_revenue=.08)
CASES=(
    ("base","base",.15,.94,1.095,1,False),("central","central",.11,1,1,1,False),
    ("adjacent_upside","upside",.085,1,.97,1,False),("central_slow_acquisition","central",.15,.90,1.16,.61,False),
    ("central_manual","central",.11,1,1.05,1,True),("upside_manual","upside",.085,1,1.045,1,True),
)


def load(file):
    with (HERE/file).open(newline="") as f:
        for row in DictReader(f):
            yield {key:decode(key,value) for key,value in row.items()}


def decode(key,value):
    if key in {"offer","unit","scenario"}:
        return value
    if "|" in value:
        return [int(n) for n in value.split("|")]
    return float(value) if "." in value else int(value)


def run_commercial(offers):
    for row in offers:
        for name,branch,churn,fee,cost,conversion,manual in CASES:
            offer={**row,"central_us_new":row[f"{branch}_us"],"fixed_opex_annual_growth":.024}
            scenario=dict(churn=churn,price_multiplier=fee,cost_multiplier=cost,new_account_multiplier=conversion)
            us,export=plan_account_sales(offer,scenario,YEARS)
            if manual:
                fraction=1-row["robot_dependent_new_account_fraction"]
                for index in range(6,YEARS):
                    us[index],export[index]=round(us[index]*fraction),round(export[index]*fraction)
            for result in simulate(TERM,offer,scenario,us,export):
                yield {"offer":row["offer"],"case":name,**result}


def markets(offers):
    for row in offers:
        u,xp,fee=(row[key] for key in ("us_sam","export_sam","annual_us_fee"))
        yield dict(offer=row["offer"],unit=row["unit"],us_eligible_accounts=u,global_eligible_accounts=u+xp,
                   us_tam=u*fee,global_tam=round(fee*(u+xp*row["export_price_fraction"])))


def funded(plans):
    for row in plans:
        first=row["first_service"]
        cumulative=peak=pv=previous_records=0
        for year in range(START,first+YEARS):
            duration=max(0,year-first+1)
            progress=min(1,duration/(TARGET-first+1))
            sites=round(row["sites"]*progress)
            records=round(row["identity_files"]*progress)
            enrolled=round(row["older_dogs_comparison"]*progress)
            possible=round(row["credible_tail_candidates_planned"]*progress)
            authorized=round(row["tail_care_authorized"]*max(0,(progress-.36)/.64))
            exposures,at30,at34=(row[key] if year==TARGET else 0 for key in
                     ("completed_repeated_n1_records","verified_restoration_at30_target","verified_restoration_at34_target"))
            young34=row["verified_age34_young_function_target"] if year==TARGET else 0
            assert 0<=at34<=at30<=exposures<=authorized<=possible
            assert at34<=young34<=exposures
            variable=(records-previous_records+.08*previous_records)*row["records_unit_cost"]+enrolled*row["ordinary_dog_cost"]
            tail=authorized*row["tail_unit_cost"]+possible*15500+exposures*42000
            reduction=.21*row["automatable_fraction"] if year>=row["robot_available"] else 0
            variable_cost=round((variable+tail)*(1-reduction))
            operations=row["annual_overhead"]+sites*row["each_site_outlay"]
            development=round(row["total_development"]/(first-START)) if year<first else 0
            capital=row["clinic_validation_capital"] if year==row["qualification_capital_year"] else 0
            cost=variable_cost+operations+development+capital
            partner=round(cost*row["partner_support_fraction"])
            gap=cost-partner
            cumulative-=gap
            peak=max(peak,-cumulative)
            pv-=gap/(1+TERM["discount_rate"])**(year-START)
            previous_records=records
            yield dict(case=row["scenario"],year=year,service_year=duration,clinic_sites=sites,
                       historic_files_reconciled=records,older_dog_comparison_assessments=enrolled,
                       verified_tail_candidates_needed=possible,tail_treatment_authorization_target=authorized,
                       complete_tail_records_target=exposures,verified_age34_young_function_target=young34,
                       restored_at_age30_target=at30,restored_at_age34_target=at34,
                       variable_cost=variable_cost,fixed_operating_cost=operations,development=development,
                       qualification_capex=capital,total_cost=cost,partner_awards_or_owner_commitments_needed=partner,
                       net_funding_gap=gap,real_discounted_cash_after_partner=round(pv),peak_funding_gap=peak)


def main():
    offers=list(load("offers.csv"))
    research=list(funded(load("programme.csv")))
    cash=list(run_commercial(offers))
    archive=dict(approved_forecast=list(engineering.approved_forecast()),tail_response_sensitivity=list(engineering.availability()),
                 repeat_measurement_sensitivity=list(engineering.variance()),aggregate_markets=list(markets(offers)),
                 commercial_cash=cash,commercial_summary=[x for x in cash if x["calendar_year"]==TARGET],
                 funded_research=research,budget_in_2036=[x for x in research if x["year"]==TARGET],
                 funded_year_10=[x for x in research if x["service_year"]==10])
    for name,data in archive.items():
        write_rows(HERE/"projections"/(name+".csv"),data)


if __name__=="__main__":
    main()
