"""E-015 replay of original compound scope, adoption, and paid/civic delivery."""

import json
from math import ceil, floor
from pathlib import Path
import sys

import field
import fixture_gate
import market


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

P=json.loads((HERE/"assumptions.json").read_text())
TARGET=P["reference_year"]


def admit(o,c,start,demand):
    installed_us=installed_export=expanded=0
    for year,(ask_us,ask_other) in enumerate(zip(*demand,strict=True),start):
        ready=year>=c["robot_year"]
        previous=installed_us+installed_export
        installed_us,installed_export=(round(x*(1-c["churn"])) for x in (installed_us,installed_export))
        rate=o["automated_starts"] if ready else o["conventional_starts"]
        crew=o["automated_site_limit"] if ready else o["conventional_site_limit"]
        qualifying=floor(rate*c["yield_rate"])
        reserves=ceil(previous*o["warranty"])
        usable=max(0,min(qualifying-reserves,floor(crew/o["physical_visit_rate"])))
        u=min(ask_us,usable,o["us_sam"]-installed_us)
        e=min(ask_other,usable-u,o["export_sam"]-installed_export)
        visits=ceil((u+e)*o["physical_visit_rate"])
        produced=u+e+reserves
        slots=max(0,produced-o["conventional_starts"]-expanded) if ready else 0
        expanded+=slots
        installed_us+=u
        installed_export+=e
        assert produced<=qualifying and visits<=crew
        yield {"year":year,"qualified_physical_work":ready,"requested_us_installations":ask_us,"requested_export_installations":ask_other,
               "actual_us_new":u,"actual_export_new":e,"post_yield_qualified_production":qualifying,"reserved_warranty_units":reserves,
               "total_manufactured_including_reserves":produced,"qualified_installer_visit_limit":crew,"actual_installer_visits":visits,
               "incremental_approved_annual_tooling_slots":slots}


def measure_cash(o,c,start,admitted):
    commercial=simulate({**P,"first_year":start},o,c,[r["actual_us_new"] for r in admitted],[r["actual_export_new"] for r in admitted])
    weight=c["cost_multiplier"]
    cash=npv=-o["initial_investment"]*weight
    peak=-npv
    prev_wc=0
    for row,capacity in zip(commercial,admitted,strict=True):
        units=capacity["actual_us_new"]+capacity["actual_export_new"]*o["export_price_fraction"]
        sold=units*o["sale"]*c["price_multiplier"]
        handling=o["automated"] if capacity["qualified_physical_work"] else o["conventional"]
        physical=capacity["total_manufactured_including_reserves"]*(o["materials"]/c["yield_rate"]+handling+o["freight"])*weight
        visits=capacity["actual_installer_visits"]*o["site_cost"]*weight
        tooling=capacity["incremental_approved_annual_tooling_slots"]*o["tooling"]*weight
        wc=sold*P["working_capital_fraction_of_revenue"]
        net=row["cash_flow_before_tax_debt"]+sold-physical-visits-tooling-(wc-prev_wc)
        prev_wc=wc
        cash+=net
        npv+=net/(1+P["discount_rate"])**row["operating_year"]
        peak=max(peak,-cash)
        yield {**row,"equipment_and_commissioning_receipts":round(sold),"sold_and_reserved_unit_costs":round(physical),
               "site_delivery_cash":round(visits),"new_line_slot_capex":round(tooling),
               "ending_working_capital":row["ending_working_capital"]+round(wc),"cash_flow_before_tax_debt":round(net),
               "cumulative_cash_including_year_zero":round(cash),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finances():
    cash,summary,production,terms=[],[],[],[]
    for key,o in P["offers"].items():
        extract="unit annual_us_tam us_sam export_sam sale annual_us_fee materials conventional automated freight physical_visit_rate site_cost".split()
        terms.append({"offer":key,**{k:o[k] for k in extract},"us_theoretical_annual_new_list":o["annual_us_tam"]*(o["sale"]+o["annual_us_fee"])})
        for case,c in P["cases"].items():
            start=o["opening"]+c["delay"]
            elapsed=TARGET-start+1
            wanted=o["target_high_us"] if case=="series_high" else None
            units=list(admit(o,c,start,plan_account_sales(o,c,elapsed,active_target=wanted)))
            flows=list(measure_cash(o,c,start,units))
            identity={"offer":key,"case":case}
            cash.extend({**identity,**r} for r in flows)
            production.extend({**identity,**r} for r in units)
            y=flows[elapsed-1]
            receipts=sum(y[k] for k in ("revenue_us","revenue_non_us","equipment_and_commissioning_receipts"))
            cost=sum(y[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex",
                                    "sold_and_reserved_unit_costs","site_delivery_cash","new_line_slot_capex"))
            summary.append({**identity,"first_paid_year":start,"us_paid_active_2036":y["us_active_end"],"export_paid_active_2036":y["non_us_active_end"],
                            "worldwide_receipts_2036":receipts,"worldwide_cash_spend_2036_before_wc":cost,
                            "worldwide_net_cash_2036":y["cash_flow_before_tax_debt"],"peak_total_financing":flows[-1]["peak_cash_deficit"],
                            "ten_year_npv":flows[-1]["npv_including_year_zero"],"business_high_active_target":wanted or "",
                            "business_high_shortfall":max(0,wanted-y["us_active_end"]) if wanted else ""})
    return {"annual_cash":cash,"cash_summary":summary,"qualified_production_and_installation":production,"market_terms":terms}


def coverage(home,venues,summaries):
    by_case={r["case"]:r for r in home}
    by_venue={r["case"]:r for r in venues}
    for case,fit_retro,fit_whole,comm,joint in (
        ("base",.20,.24,.24,.18),("central",.58,.66,.71,.40),("series_high",.82,.86,.84,.62)
    ):
        scopes=by_case[case]
        paid={r["offer"]:r["us_paid_active_2036"] for r in summaries if r["case"]==case}
        retro=floor(paid["whole_surface_retrofit"]*fit_retro/1.12)
        whole=floor(paid["whole_fixture_replacement"]*fit_whole/1.17)
        total=retro+round(.80*whole)
        demand=scopes["qualified_full_home_fixture"]
        linked=round(total*joint)
        max_joint=scopes["same_original_product_home_and_paid_configuration_shared_with_e014"]
        public=floor(paid["public_operator_outfitting_and_maintenance"]*comm)
        public_need=by_venue[case]["independently_eligible_public_facing_sites"]
        assert total<=demand and linked<=max_joint and public<=public_need,(case,total,demand,linked,max_joint,public,public_need)
        for label,n,delivered in (("home_full_automatic",demand,total),("same_home_with_e014",max_joint,linked),("public_facing_sites",public_need,public)):
            yield {"case":case,"scope":label,"verified_independent_scope_denominator":n,
                   "lead_sites_or_distinct_home_coverage_after_overlap":delivered,"other_qualified_providers_needed":n-delivered}


def proof_cost():
    for item,count,unit in (
        ("original parts and original fixture-region prototype qualification",2,910000),
        ("independent matched routine and region instrument study",130,8900),
        ("original documented occupied home studies",50,14200),
        ("original civic sites and independent operators",14,112000),
        ("linked E-014 coordinated outcome and repeat-use evaluation",48,41900),
        ("maintenance and visibility audit and independent reporting",1,1025000),
    ):
        yield {"evidence_expense":item,"original_planning_units":count,"unit_cost":unit,"real_2026_cost":unit*count}


def main():
    homes,tenure=market.homes()
    public=list(market.civic())
    financial=finances()
    tables={"approved_forecast":list(market.forecast()),"single_original_departure_scope":list(fixture_gate.examples()),
            "home_adoption":homes,"original_tenure_case_rates":tenure,"high_household_backcast":list(market.field_ramp(homes)),
            "public_service_adoption":public,"water_and_public_capacity":list(market.operating_sensitivities()),
            "surface_joint_risk":list(market.marker_sensitivities()),"funded_public_program_over_time":list(market.civic_program(public)),
            "national_active_one_percent_examples":list(market.population_evidence()),
            "qualified_coverage_and_gaps":list(coverage(homes,public,financial["cash_summary"])),
            "independent_study_budget":list(proof_cost()),**field.fixtures(),**financial}
    for name,rows in tables.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
