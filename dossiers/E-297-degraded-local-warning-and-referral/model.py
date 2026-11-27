"""Forecast resilient local care delivery and separately contracted continuity products."""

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
    if key in {"case","offer"}:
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


def operating(cases):
    for p in cases:
        cumulative = pv = previous = 0
        for year in range(START,p["opening"]+YEARS):
            age = max(0,year-p["opening"]+1)
            ramp = RAMP[age-1] if age else 0
            homes = round(p["households_target"]*ramp)
            replacements = round(previous*.07)
            added = max(0,homes-previous)
            previous = homes
            unit_cash = p["installed_unit_cash"]*(.94 if year>=p["robotics_year"] else 1)
            physical_cash = round((added+replacements)*unit_cash)
            local = homes*p["annual_local_and_channel_cash"]
            staff = homes*p["annual_dispatch_cash"]
            fixed = round(p["field_and_core_cost"]*(.13+.87*ramp)) if age else 0
            prep = round(p["prep"]/(p["opening"]-START)) if year<p["opening"] else 0
            cost = physical_cash+local+staff+fixed+prep
            supported = round(cost*p["existing_payer_fraction"])
            sponsor = round(cost*p["new_public_fraction"])
            gap = cost-supported-sponsor
            cumulative += gap
            pv += gap/(1+RATE)**(year-START)
            ack = p["carrier_given_primary_loss"]*p["named_ack_given_carrier"]*(1-p["common_failure"])
            eff_negative = p["negative_days_per_cell"]/p["design_effect"]
            false_u = 1-.05**(1/eff_negative)
            yield dict(case=p["case"],year=year,operating_year=age,supported_households=homes,
                       annual_new_units=added,annual_replacement_units=replacements,install_and_replacement_cash=physical_cash,
                       service_and_channel_cash=local,staffed_dispatch_cash=staff,fixed_and_field=fixed,startup_cash=prep,
                       total_expense=cost,existing_payer=supported,proposed_new_public=sponsor,residual=gap,
                       cumulative_residual=cumulative,discounted_residual=round(pv),
                       illustrative_referral_ack=round(ack,6),
                       full_chain_reliability_sensitivity=round(p["local_detection"]*ack,6),
                       original_test_households=p["qualified_trial_homes"] if year==TARGET else 0,
                       stratified_sample_homes=p["sampled_homes"] if year==TARGET else 0,
                       test_opportunities_per_positive_cell=p["original_positive_per_cell"] if year==TARGET else 0,
                       zero_false_upper_sensitivity=round(false_u,7),
                       exact_design_numeric_target=(year==TARGET and p["local_detection"]>=.95 and ack>=.90 and false_u<=.01
                                                    and p["qualified_trial_homes"]>=1000 and p["sampled_homes"]>=100
                                                    and bool(p["exact_local_scope_assumed"])))


def main():
    offers = load("offers.csv")
    op = list(operating(load("programme.csv")))
    sales = list(commercial(offers))
    output = dict(markets=list(market(offers)),programme_cash=op,programme_2036=[r for r in op if r["year"]==TARGET],
                  programme_year_10=[r for r in op if r["operating_year"]==YEARS],commercial_cash=sales,
                  commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                  commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                  channel_sensitivity=list(engineering.referral_reliability()),sample_sensitivity=list(engineering.zero_false_warning_size()))
    for filename, rows in output.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
