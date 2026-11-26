"""Replay E-109 forecasts, observation operations, and ground service cash."""
import json
from math import floor
from pathlib import Path
import sys

import acceptance
import adoption
import operations

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TERMS=json.loads((HERE/"assumptions.json").read_text())


def capacity(offer, case, first, ramp):
    domestic = abroad = expanded = 0
    retention = 1-case["churn"]
    for year, (asked_us, asked_export) in enumerate(zip(*ramp,strict=True),first):
        domestic, abroad = round(domestic*retention), round(abroad*retention)
        automation = year>=case["robot_year"] and offer["automated_prep_per_new"]>0
        plan = "automated" if automation else "conventional"
        openings = offer[f"{plan}_account_additions_limit"]
        hours_available = offer[f"{plan}_paid_hours"]
        ongoing_hours = (domestic+abroad)*offer["support_hours_retained"]
        new_hours = offer["support_hours_new"]-(offer["automated_prep_per_new"] if automation else 0)
        slots = max(0,min(openings,floor((hours_available-ongoing_hours)/new_hours)))
        actual_us = min(asked_us,slots,offer["us_sam"]-domestic)
        actual_export = min(asked_export,slots-actual_us,offer["export_sam"]-abroad)
        total = actual_us+actual_export
        actual_hours = ongoing_hours+total*new_hours
        assert total<=openings and actual_hours<=hours_available
        added = max(0,total-offer["conventional_account_additions_limit"]-expanded)
        expanded += added
        domestic += actual_us
        abroad += actual_export
        yield {
            "year":year,"qualified_physical_automation":automation,"new_us_requested":asked_us,
            "new_export_requested":asked_export,"new_us_accepted":actual_us,"new_export_accepted":actual_export,
            "new_capacity":openings,"available_staff_hours":hours_available,"actual_staff_hours":round(actual_hours,3),
            "new_tools_for_capacity":added
        }


def paid_cash(offer, case, first, capacities):
    cashflows = simulate({**TERMS,"first_year":first},offer,case,
                         [r["new_us_accepted"] for r in capacities],[r["new_export_accepted"] for r in capacities])
    multiplier = case["cost_multiplier"]
    balance = pv = -offer["initial_investment"]*multiplier
    peak = -balance
    previous_wc = 0
    for flow,cap in zip(cashflows,capacities,strict=True):
        u,e = cap["new_us_accepted"],cap["new_export_accepted"]
        initial_cash = (u+e*offer["export_price_fraction"])*offer["initial_payment"]*case["price_multiplier"]
        supplies = (u+e)*offer["deploy_hardware_cash"]*multiplier
        upkeep = cap["actual_staff_hours"]*offer["human_hour_cost"]*multiplier
        capex = cap["new_tools_for_capacity"]*offer["incremental_tool_capex_per_unit"]*multiplier
        wc = initial_cash*TERMS["working_capital_fraction_of_revenue"]
        net = flow["cash_flow_before_tax_debt"]+initial_cash-supplies-upkeep-capex-(wc-previous_wc)
        previous_wc=wc
        balance+=net
        pv+=net/(1+TERMS["discount_rate"])**flow["operating_year"]
        peak=max(peak,-balance)
        yield {
            **flow, "initial_setup_and_asset_receipts":round(initial_cash),"hardware_and_logistics":round(supplies),
            "staff_service_and_installation":round(upkeep),"expansion_tooling_capex":round(capex),
            "ending_working_capital":flow["ending_working_capital"]+round(wc),"cash_flow_before_tax_debt":round(net),
            "cumulative_cash_including_year_zero":round(balance),"peak_cash_deficit":round(peak),
            "npv_including_year_zero":round(pv)
        }


def finances():
    year_rows, production, summary, market=[],[],[],[]
    take="unit annual_us_tam us_sam export_sam initial_payment annual_us_fee deploy_hardware_cash support_hours_new support_hours_retained human_hour_cost".split()
    for name,offer in TERMS["offers"].items():
        market.append({"offer":name,**{k:offer[k] for k in take},
                       "first_year_us_addressable_list":offer["annual_us_tam"]*(offer["initial_payment"]+offer["annual_us_fee"])})
        for case_name,case in TERMS["cases"].items():
            first = offer["first_year"]+case["delay"]
            age = TERMS["reference_year"]-first+1
            target = offer["series_high_target"] if case_name=="series_high" else None
            plan = plan_account_sales(offer,case,age,active_target=target)
            capacity_rows=list(capacity(offer,case,first,plan))
            cash_rows=list(paid_cash(offer,case,first,capacity_rows))
            identity={"offer":name,"case":case_name}
            production.extend({**identity,**r} for r in capacity_rows)
            year_rows.extend({**identity,**r} for r in cash_rows)
            y = cash_rows[age-1]
            cost_names=("variable_cash_cost fixed_cash_opex ongoing_cash_capex hardware_and_logistics "
                        "staff_service_and_installation expansion_tooling_capex").split()
            summary.append({
                **identity,"first_paid_year":first,"paid_us_accounts_2036":y["us_active_end"],
                "paid_export_accounts_2036":y["non_us_active_end"],
                "global_receipts_2036":y["initial_setup_and_asset_receipts"]+y["revenue_us"]+y["revenue_non_us"],
                "global_spend_before_working_capital_2036":sum(y[k] for k in cost_names),
                "global_net_cash_2036":y["cash_flow_before_tax_debt"],
                "peak_financing":cash_rows[-1]["peak_cash_deficit"],"ten_year_npv":cash_rows[-1]["npv_including_year_zero"],
                "series_high_goal":target or "","series_high_active_paid_shortfall":max(0,target-y["us_active_end"]) if target else ""
            })
    return {"annual_cash":year_rows,"commissioning_and_support_capacity":production,"cash_summary":summary,"market_terms":market}


def providers(wider,summary):
    route_scenarios=(
        ("local_unaided_visibility_membership","paid_forecast_membership_people_all_providers",(.078,.57,.84)),
        ("accessible_hosting_and_program_license","public_hosting_venues",(.59,.74,.89)),
        ("independent_observatory_monitoring_and_assurance","us_independent_technical_monitoring_customers",(.60,.67,.85))
    )
    for row in wider:
        mode = row["case"]
        cash = {r["offer"]:r for r in summary if r["case"]==mode}
        for name,goal,factors in route_scenarios:
            qualification = dict(zip(("base","central","series_high"),factors,strict=True))[mode]
            needed = row[goal]
            covered = floor(qualification*cash[name]["paid_us_accounts_2036"])
            assert covered<=needed,(mode,name,covered,needed)
            yield {"case":mode,"offer":name,"active_reach_target":needed,"lead_scope_qualified":covered,"additional_market_gap":needed-covered}


def main():
    wider=list(adoption.wider_reach())
    cash=finances()
    outputs={
        "approved_forecast":list(adoption.forecasts()), "annual_us_service_uptake":wider,
        "series_high_service_backcast":list(adoption.high_backcast(wider)),
        "orbital_and_photometry_sizing":list(adoption.orbital_sizing()),
        "funded_public_monitoring":list(adoption.monitoring_budget()),
        "seasonal_night_capacity_sensitivity":list(operations.seasonal_campaign()),
        "predeclared_forecast_service_examples":[{"case":name,**r} for name,r in operations.forecast_examples().items()],
        "independent_qualification_budget":list(adoption.validation()),
        "lead_providers_and_scope_gap":list(providers(wider,cash["cash_summary"])),**cash
    }
    for group,records in acceptance.examples().items():
        outputs[f"original_{group}_examples"]=[
            {"case":name,**(value if isinstance(value,dict) else {"passed":value})} for name,value in records.items()
        ]
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
