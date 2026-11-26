"""Reproduce E-051 encounter, operating, capacity and finance scenarios."""

from json import loads
from math import ceil, floor
from pathlib import Path
import sys

from field import fixtures
from reach import backcast, first_outcome_chain, fleet_negatives, planning, population, sampling_near_cutoffs, vehicle_turnover


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=loads((HERE/"assumptions.json").read_text())
TARGET=P["target"]


def forecast():
    assumptions={
        "restricted":(.91,.68,.53,.30,.014,.025,.18,.85),
        "central":(.987,.88,.74,.54,.05,.15,.38,.94),
        "rapid":(.999,.965,.90,.77,.18,.36,.63,.985),
    }
    for case,(bench,paid,each,broad,strict,five,vehicle,alternative) in assumptions.items():
        recurring=bench*paid
        observed=recurring*each
        twentyfive=observed*broad
        ninety=twentyfive*strict
        ordered=(1-ninety)*alternative
        yield {"case":case,"qualified_bench":bench,"installed_and_paid":round(recurring,8),
               "qualifies_each_building_scope":round(observed,8),"buildings_25":round(twentyfive,8),
               "buildings_90":round(ninety,8),"five_settings_90":round(ninety*five,8),
               "buildings_and_vehicle_25":round(twentyfive*vehicle,8),
               "ordered_matched_fallback":round(ordered,8),"strict_share_in_ordered_outcomes":round(ninety/(ninety+ordered),8)}


def cap_admissions(offer,case,opening,demand):
    h=offer["hardware"]
    annual=[]
    running=[0,0]
    for t,(us,export) in enumerate(zip(*demand),1):
        y=opening+t-1
        keep=[round(x*(1-case["churn"])) for x in running]
        qualified=y>=case["physical_ready"]+int(h["readiness_wait"] if h else 0)
        spare_output=opening_stock_spares=available=0
        if h:
            started=h["physical_start_qualified" if qualified else "physical_start_manual"]
            spare_output=floor(started*case["yield"])
            opening_stock_spares=ceil(sum(running)*h["annual_warranty_of_prior_stock"])
            assert opening_stock_spares<=spare_output,(offer["unit"],y,opening_stock_spares,spare_output)
            completed=h["qualified_completion_cap" if qualified else "pre_automation_completion_cap"]
            available=min(spare_output-opening_stock_spares,completed)
        else:
            available=us+export
        room=[offer["us_sam"]-keep[0],offer["export_sam"]-keep[1]]
        domestic=min(us,room[0],available)
        accepted=[domestic,min(export,room[1],available-domestic)]
        running=[still+n for still,n in zip(keep,accepted)]
        annual.append({"calendar_year":y,"physical_automation_scope_ready":qualified,"new_u_s_requested":us,
                       "new_export_requested":export,"u_s_admitted":accepted[0],"export_admitted":accepted[1],
                       "post_yield_packages":spare_output if h else "","reserve_packages":opening_stock_spares if h else "",
                       "completed_new_package_capacity":available if h else "","new_physical_installs":sum(accepted) if h else 0,
                       "conventional_field_installs":sum(accepted) if h and not qualified else 0})
    return annual


def finance(offer,case,launch,annual):
    h=offer["hardware"]
    term={**P,"first_year":launch}
    up=[r["u_s_admitted"] for r in annual]
    ep=[r["export_admitted"] for r in annual]
    cumulative=npv=-offer["initial_investment"]*case["cost_multiplier"]
    peak=-cumulative
    prior_working_capital=0.
    for row,delivery in zip(simulate(term,offer,case,up,ep),annual):
        new=row["new_us_accounts"]+row["new_non_us_accounts"]
        parts=field=kit=0.
        if h:
            parts=(new+delivery["reserve_packages"])*h["parts_and_factory_before_yield"]/case["yield"]*case["cost_multiplier"]
            approved_rate=h["qualified_field_cost"] if delivery["physical_automation_scope_ready"] else h["conventional_field_cost"]
            field=(new+delivery["reserve_packages"])*approved_rate*case["cost_multiplier"]
            billing=row["new_us_accounts"]+offer["export_price_fraction"]*row["new_non_us_accounts"]
            kit=billing*h["installation_sale"]*case["price_multiplier"]
        kit_working_capital=P["working_capital_fraction_of_revenue"]*kit
        flow=row["cash_flow_before_tax_debt"]+kit-parts-field-(kit_working_capital-prior_working_capital)
        prior_working_capital=kit_working_capital
        cumulative+=flow
        npv+=flow/(1+P["discount_rate"])**row["operating_year"]
        peak=max(peak,-cumulative)
        yield {**row,"cash_flow_before_tax_debt":round(flow),"additional_hardware_revenue":round(kit),
               "parts_manufacturing_and_warranty":round(parts),"field_installation_and_service":round(field),
               "ending_working_capital":row["ending_working_capital"]+round(kit_working_capital),
               "cumulative_cash_including_year_zero":round(cumulative),"peak_cash_deficit":round(peak),
               "npv_including_year_zero":round(npv)}


def commercial():
    assumptions,detail,capacity,summary=[],[],[],[]
    for name,o in P["offers"].items():
        terms=("setting","unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        assumptions.append({"offer":name,**{k:o[k] for k in terms},"annual_u_s_tam_at_list":o["us_tam"]*o["annual_us_fee"],
                            "first_installed_package_bill":o["hardware"]["installation_sale"] if o["hardware"] else 0})
        for case,c in P["cases"].items():
            launch=o["launch"]+c["delay"]
            want=o["high_active"] if case=="series_high" else None
            cap=cap_admissions(o,c,launch,plan_account_sales(o,c,TARGET-launch+1,active_target=want))
            rows=list(finance(o,c,launch,cap))
            terms={"offer":name,"case":case}
            detail.extend({**terms,**r} for r in rows)
            capacity.extend({**terms,**r} for r in cap)
            r=rows[TARGET-launch]
            receipts=r["revenue_us"]+r["revenue_non_us"]+r["additional_hardware_revenue"]
            cost=sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex",
                                    "parts_manufacturing_and_warranty","field_installation_and_service"))
            summary.append({**terms,"scope":o["setting"],"commercial_opening":launch,"u_s_paid_2036":r["us_active_end"],
                            "export_paid_2036":r["non_us_active_end"],"global_2036_receipts":receipts,"global_2036_cash_and_capital_costs":cost,
                            "global_2036_operating_cash":r["cash_flow_before_tax_debt"],
                            "initial_prep_cost":round(o["initial_investment"]*c["cost_multiplier"]),
                            "peak_financing":rows[-1]["peak_cash_deficit"],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                            "series_high_selected_operator_target":want if want else "",
                            "series_high_target_shortfall":max(0,want-r["us_active_end"]) if want else ""})
    return {"market_terms":assumptions,"annual_cash":detail,"capacity_and_warranty":capacity,"cash_summary":summary}


def gap(plans,finance_rows):
    installed={r["scope"]:round(r["u_s_paid_2036"]*P["offers"][r["offer"]]["standalone_high_physical_scope_verified"])
               for r in finance_rows if r["case"]=="series_high"}
    for row in plans:
        if row["case"]=="series_high":
            s=row["setting"]
            target=row["fitted_units"]
            yield {"setting":s,"national_high_fitted_units":target,"standalone_maturing_operator_eligible_units":installed[s],
                   "required_from_additional_operators":target-installed[s]}


def residence_funding(backcasts):
    annual=next(r["qualified_additions_or_refits_per_year_in_two_year_interval"] for r in backcasts
                if r["setting"]=="residence" and r["annual_retention_in_qualified_stock"]==.985 and r["year"]==2036)
    for installed_price in (325,625,1000):
        for eligible_share in (.10,.30):
            rebate=200
            yield {"qualified_annual_updates":annual,"hypothetical_installed_paid_cost_real_2026":installed_price,
                   "annual_total_market_gross_equivalent":annual*installed_price,"hypothetical_means_tested_share":eligible_share,
                   "rebate_per_qualified_update":rebate,"annual_public_outlay_before_admin":round(eligible_share*annual*rebate)}


def evidence_budget():
    for component,item,units,price in (
        ("field","independent original doorways in all five scopes",150,10700),
        ("field","original entry, negative, closing and hold-open audits",2400,155),
        ("field","separately authorized mains and network-loss validation",255,1020),
        ("field","weather, accessibility, authority and evidence methods",5,178000),
        ("population","screened original site or vehicle geographic frames",22500,152),
        ("population","completed original encounters and negatives qualification checks",76000,66),
        ("population","matched field records audit, missingness recontact and weighting",1,1570000),
    ):
        yield {"component":component,"scope":item,"planned_units":units,"real_2026_unit_cost":price,"budget_real_2026":units*price}


def main():
    plans,subtypes=planning()
    high=list(backcast(plans))
    firms=commercial()
    data={**fixtures(),**population(plans),**firms,"source_forecast":list(forecast()),"adoption":plans,"approach_frame":subtypes,
          "high_supply_backcast":high,"vehicle_factory_turnover":list(vehicle_turnover(plans)),
          "physical_first_outcome_chain":list(first_outcome_chain()),"field_negative_frequency":list(fleet_negatives()),"sampling_sensitivity":list(sampling_near_cutoffs()),
          "outside_supply":list(gap(plans,firms["cash_summary"])),"national_residential_funding":list(residence_funding(high)),
          "independent_study_budget":list(evidence_budget())}
    for name,rows in data.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
