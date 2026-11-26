"""Replay compound effects, paid adoption, installed capacity and funded access."""

import json
from math import ceil, floor
from pathlib import Path
import sys

import adoption
import field
import session_gate


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows
P=json.loads((HERE/"assumptions.json").read_text())
TARGET=P["reference_year"]


def qualified_sales(o,c,launch,demand):
    installed_u=installed_e=expanded=0
    for year,(u,e) in enumerate(zip(*demand,strict=True),launch):
        ready=year>=c["robot_year"]
        previous=installed_u+installed_e
        installed_u,installed_e=(round(x*(1-c["churn"])) for x in (installed_u,installed_e))
        starts=o["automated_unit_starts"] if ready else o["conventional_unit_starts"]
        crew=o["automated_approved_site_visits"] if ready else o["conventional_approved_site_visits"]
        good=floor(starts*c["actual_unit_yield"])
        reserves=ceil(previous*o["replacement_share"])
        sites_available=floor(crew/o["site_visit_fraction"])
        delivered_us=min(u,o["us_sam"]-installed_u,max(0,good-reserves),sites_available)
        delivered_ex=min(e,o["export_sam"]-installed_e,max(0,good-reserves-delivered_us),sites_available-delivered_us)
        active_adds=delivered_us+delivered_ex
        produced=active_adds+reserves
        approved_visits=ceil(active_adds*o["site_visit_fraction"])
        tool=0
        if ready:
            tool=max(0,produced-o["conventional_unit_starts"]-expanded)
            expanded+=tool
        installed_u+=delivered_us
        installed_e+=delivered_ex
        assert produced<=good and approved_visits<=crew
        yield {"year":year,"approved_qualified_physical_automation":ready,"ordered_us":u,"ordered_export":e,
               "installed_us":delivered_us,"installed_export":delivered_ex,"post_yield_accepted_unit_capacity":good,
               "units_reserved_for_prior_customers":reserves,"total_new_units_and_reserves":produced,
               "approved_annual_site_capacity":crew,"actual_site_visits":approved_visits,"new_tested_production_slots":tool}


def cash(o,c,launch,installed):
    base=simulate({**P,"first_year":launch},o,c,[r["installed_us"] for r in installed],[r["installed_export"] for r in installed])
    cumulative=npv=-o["initial_investment"]*c["cost_multiplier"]
    peak=-cumulative
    old_wc=0
    for r,p in zip(base,installed,strict=True):
        equipment=(p["installed_us"]+p["installed_export"]*o["export_price_fraction"])*o["list_hardware"]*c["price_multiplier"]
        labor=o["automated"] if p["approved_qualified_physical_automation"] else o["ordinary"]
        parts=(o["part"]/c["actual_unit_yield"]+labor+o["freight"])*p["total_new_units_and_reserves"]*c["cost_multiplier"]
        sites=p["actual_site_visits"]*o["site_visit_cash"]*c["cost_multiplier"]
        tooling=p["new_tested_production_slots"]*o["slot_cost"]*c["cost_multiplier"]
        wc=equipment*P["working_capital_fraction_of_revenue"]
        flow=r["cash_flow_before_tax_debt"]+equipment-parts-sites-tooling-(wc-old_wc)
        old_wc=wc
        cumulative+=flow
        npv+=flow/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-cumulative)
        yield {**r,"equipment_and_installation_receipts":round(equipment),"materials_labor_spares_and_freight":round(parts),
               "professional_site_delivery_cash":round(sites),"factory_ramp_capex":round(tooling),
               "ending_working_capital":r["ending_working_capital"]+round(wc),
               "cash_flow_before_tax_debt":round(flow),"cumulative_cash_including_year_zero":round(cumulative),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def offers():
    annual,summaries,production,tam=[],[],[],[]
    for name,o in P["offers"].items():
        terms="unit us_tam us_sam export_sam list_hardware annual_us_fee part ordinary automated freight site_visit_fraction site_visit_cash".split()
        tam.append({"offer":name,**{k:o[k] for k in terms},"us_annual_new_addressable_value_at_list":o["us_tam"]*(o["list_hardware"]+o["annual_us_fee"])})
        for name_case,c in P["cases"].items():
            starts=o["start"]+c["delay"]
            through=TARGET-starts+1
            required=o["high_paid"] if name_case=="series_high" else None
            deliveries=list(qualified_sales(o,c,starts,plan_account_sales(o,c,through,active_target=required)))
            projections=list(cash(o,c,starts,deliveries))
            identity={"offer":name,"case":name_case}
            production.extend({**identity,**row} for row in deliveries)
            annual.extend({**identity,**row} for row in projections)
            at=projections[through-1]
            worldwide=sum(at[k] for k in ("revenue_us","revenue_non_us","equipment_and_installation_receipts"))
            spend=sum(at[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","materials_labor_spares_and_freight",
                                      "professional_site_delivery_cash","factory_ramp_capex"))
            summaries.append({**identity,"first_paid_installation_year":starts,"active_paid_us_2036":at["us_active_end"],"active_paid_export_2036":at["non_us_active_end"],
                              "worldwide_receipts_2036":worldwide,"worldwide_spend_2036_before_working_capital":spend,
                              "worldwide_net_cash_2036":at["cash_flow_before_tax_debt"],"peak_financing_need":projections[-1]["peak_cash_deficit"],
                              "ten_year_npv":projections[-1]["npv_including_year_zero"],"lead_series_high_target":required or "",
                              "unfilled_lead_target_in_2036":max(0,required-at["us_active_end"]) if required else ""})
    return {"annual_offer_cash":annual,"cash_summary":summaries,"production_and_installation_limits":production,"market_terms":tam}


def high_shortfall(population,cash):
    scope=next(r for r in population if r["case"]=="series_high")
    target=scope["qualified_primary_one_request_recurrent_homes"]
    active={r["offer"]:r["active_paid_us_2036"] for r in cash if r["case"]=="series_high"}
    count_assumptions=(("mass_one_confirmation_seat",.82,1.14),("integrated_replacement_fixture",.85,1.19),("accessible_home_and_fitting",.88,1.06))
    homes=[floor(active[k]*pass_share/average) for k,pass_share,average in count_assumptions]
    for duplicate in (0,.20,.35):
        distinct=homes[0]+round(sum(homes[1:])*(1-duplicate))
        yield {"qualifying_scope":"original_one_confirmation_households","lead_offer_overlap":duplicate,
               "series_high_scope_need":target,"modeled_distinct_lead_households":distinct,"remaining_other_qualified_delivery":target-distinct}
    adaptive_target=scope["also_verified_adaptive_in_original_configuration"]
    # Adaptive-only controllers earn branch credit through observed same-fixture eligible use. They add no primary homes.
    primary_with_adapt=round((homes[0]+.80*sum(homes[1:]))*.40)
    paired_kit=round(active["personalized_controls_kit"]*.73/1.16)
    for dup in (.12,.34):
        delivered=primary_with_adapt+round(paired_kit*(1-dup))
        yield {"qualifying_scope":"same_fixture_verified_adaptation","lead_offer_overlap":dup,
               "series_high_scope_need":adaptive_target,"modeled_distinct_lead_households":delivered,"remaining_other_qualified_delivery":adaptive_target-delivered}


def qualification_by_case(population,cash):
    cohorts={r["case"]:r for r in population}
    for label,pass_rates,attached,kit_pass in (
        ("base",(.21,.23,.48),.15,.13),
        ("central",(.62,.64,.69),.36,.49),
        ("series_high",(.82,.85,.88),.40,.73),
    ):
        active={r["offer"]:r["active_paid_us_2036"] for r in cash if r["case"]==label}
        scope=cohorts[label]
        converted=[]
        keys=("mass_one_confirmation_seat","integrated_replacement_fixture","accessible_home_and_fitting")
        for key,fraction,grouping in zip(keys,pass_rates,(1.14,1.19,1.06),strict=True):
            count=floor(active[key]*fraction/grouping)
            converted.append(count)
            yield {"case":label,"modeled_lead":key,"paid_end_us":active[key],"used_scope_fraction":fraction,
                   "units_per_independent_qualified_home":grouping,"independent_households_verified_before_overlap":count,
                   "national_home_scope_requirement":scope["qualified_primary_one_request_recurrent_homes"]}
        distinct=converted[0]+round(.80*sum(converted[1:]))
        assert distinct<=scope["qualified_primary_one_request_recurrent_homes"]
        adapt=floor(active["personalized_controls_kit"]*kit_pass/1.16)
        assert round(distinct*attached)+round(adapt*.88)<=scope["also_verified_adaptive_in_original_configuration"]
        yield {"case":label,"modeled_lead":"personalized_controls_kit_same_article_adaptive_branch","paid_end_us":active["personalized_controls_kit"],
               "used_scope_fraction":kit_pass,"units_per_independent_qualified_home":1.16,
               "independent_households_verified_before_overlap":adapt,"national_home_scope_requirement":scope["also_verified_adaptive_in_original_configuration"]}


def engineering_and_evidence_budget():
    for task,qty,rate in (
        ("independent temperatures, pressure, safety fixture scope and conformance records",2,620000),
        ("48 households recruited and independently commissioned study",48,7200),
        ("independent original matched and privacy-preserving outcomes",360,4550),
        ("separately supported accessibility, recruitment and outcome review",220,6900),
        ("design approval for original photos-free, offline, fault and electrical data system",1,1100000),
        ("quality control and independent outcomes through final analysis",1,910000),
    ):
        yield {"evidence_component":task,"planning_quantity":qty,"unit_real_2026_cost":rate,"total_real_2026_cost":qty*rate}


def main():
    cases,tenure=adoption.adoption()
    high=next(r["qualified_primary_one_request_recurrent_homes"] for r in cases if r["case"]=="series_high")
    schedule=list(adoption.high_roadmap(high))
    finance=offers()
    outputs={"approved_forecast":list(adoption.forecast()),"national_and_access_adoption":cases,"tenure_installation_and_use":tenure,
             "high_active_backcast":schedule,"field_installation_capacity":list(adoption.installers(schedule)),
             "per_use_heat_water_and_timing":list(adoption.intervention_resources()),"combined_stage_and_evidence_risk":list(adoption.quality_sensitivities()),
             "funded_access_ten_year_budget":list(adoption.funded_access()),"other_provider_requirements_at_series_high":list(high_shortfall(cases,finance["cash_summary"])),
             "lead_paid_to_qualified_home_by_case":list(qualification_by_case(cases,finance["cash_summary"])),
             "engineering_and_evidence_budget":list(engineering_and_evidence_budget()),"seated_session_score_examples":list(session_gate.fixtures()),
             "national_one_percent_evidence_examples":list(field.quantification()),"paired_effort_sizing":list(field.pair_planning()),**field.field_outputs(),**finance}
    for filename,data in outputs.items():
        write_rows(HERE/"projections"/f"{filename}.csv",data)


if __name__=="__main__":
    main()
