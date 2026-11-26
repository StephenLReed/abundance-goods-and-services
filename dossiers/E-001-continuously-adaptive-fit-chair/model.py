"""E-001 physical, paired-use, diffusion, capacity and finance replays."""

from json import loads
from math import ceil, floor, log2
from pathlib import Path
import sys

from bench import fixtures as bench
from field import fixtures as field


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=loads((HERE/"assumptions.json").read_text())
TARGET=P["target"]
HOUSEHOLDS=round(P["census_households_2025"]*(1+P["household_annual_growth"])**(TARGET-2025))


def forecast():
    models={
        "restricted":(.33,(.62,.48,.47,.45,.31,.84),(.81,.66,.66,.68,.52,.93)),
        "central":(.62,(.77,.67,.62,.57,.43,.89),(.955,.82,.84,.78,.67,.96)),
        "fast_manufacturing":(.82,(.87,.82,.77,.71,.63,.93),(.989,.95,.95,.90,.85,.98)),
    }
    def state(technical,ergo,field_probability,quiet,shape,manual):
        benefit=technical*ergo
        paid=benefit*field_probability
        return technical,benefit,paid,paid*shape,paid*quiet,(1-paid)*manual
    for case,(w,low,high) in models.items():
        mix=[(1-w)*a+w*b for a,b in zip(state(*low),state(*high))]
        values=[round(z,9) for z in mix]
        yield dict(zip(("case","technical_loaded_fit","technical_and_comfort","main_with_paid_field","all_three_literal_shapes",
                        "quiet_high_duty_extension","ordered_passive_or_manual","active_share_in_ordered_outcomes"),[case,*values,round(mix[2]/(mix[2]+mix[5]),9)]))


def adoption():
    inputs={
        "base":((.009,.017,.033,.056,.135),(.001,.003,.008,.014,.034),1.06,1.01),
        "central":((.08,.14,.205,.28,.445),(.022,.041,.064,.089,.134),1.18,1.10),
        "series_high":((.928,.940,.950,.959,.973),(.885,.892,.900,.905,.918),1.69,1.65),
    }
    overview,detail=[],[]
    for case,(functional,literal,functional_per_home,literal_per_home) in inputs.items():
        group,extra=0,0
        for i,(f,l) in enumerate(zip(functional,literal)):
            n=(i+1)*HOUSEHOLDS//5-i*HOUSEHOLDS//5
            a=round(n*f)
            b=round(n*l)
            group+=a
            extra+=b
            detail.append({"case":case,"original_income_rank_fifth":i+1,"original_occupied_households":n,
                           "active_functional_share":f,"verified_literal_share":l,"homes_using_qualified_functional_fit":a,
                           "homes_using_fully_reshaping_chairs":b})
        all_stock=round(group*functional_per_home)
        literal_stock=round(extra*literal_per_home)
        assert literal_stock<=all_stock
        overview.append({"case":case,"original_occupied_households":HOUSEHOLDS,"functionally_qualified_households":group,
                         "functional_household_share":round(group/HOUSEHOLDS,9),"fully_reshaping_households":extra,
                         "literal_household_share":round(extra/HOUSEHOLDS,9),"average_active_functionally_qualified_chairs_per_qualified_home":functional_per_home,
                         "average_actively_reshaping_chairs_per_literal_home":literal_per_home,
                         "functionally_qualified_chairs_in_active_households":all_stock,"fully_reshaping_chairs_in_active_households":literal_stock})
    return {"adoption":overview,"adoption_by_income_rank":detail}


def high_backcast(tables):
    high=next(r for r in tables if r["case"]=="series_high")
    for scope,goals,share in (
        ("functional_homes",high["functionally_qualified_households"],(.065,.24,.58,1.)),
        ("literal_homes",high["fully_reshaping_households"],(.045,.19,.53,1.)),
        ("literal_chairs",high["fully_reshaping_chairs_in_active_households"],(.031,.144,.461,1.)),
    ):
        for retention in (.94,.97,.985):
            last=0
            for y,f in zip((2030,2032,2034,2036),share):
                target=round(goals*f)
                entering=ceil((target-last*retention**2)/(1+retention))
                yield {"scope":scope,"annual_verified_active_retention":retention,"year":y,"year_end_in_active_use":target,
                       "active_additions_or_requalifications_per_year_during_two_year_step":entering}
                last=target


def supply_sensitivity(backcasts):
    need=next(r["active_additions_or_requalifications_per_year_during_two_year_step"] for r in backcasts
              if r["scope"]=="literal_chairs" and r["year"]==TARGET and r["annual_verified_active_retention"]==.97)
    for reused in (0,.15,.30):
        for yield_rate,site in ((.94,900000),(.975,2400000),(.988,6400000)):
            actual=ceil(need*(1-reused))
            starts=ceil(actual/yield_rate)
            yield {"literal_seat_additions_or_requalification_per_year":need,
                   "qualifying_reuse_or_reconfiguration_share_of_additions":reused,"post_yield_virgin_units_needed":actual,
                   "finished_goods_yield":yield_rate,"factory_starts_required":starts,"starts_per_factory_equivalent_at_capacity":site,
                   "factory_equivalents":ceil(starts/site),"annual_gross_domestic_at_450_per_virgin_unit":actual*450}


def access_funding(adopted,supply):
    high_stock=next(r["fully_reshaping_chairs_in_active_households"] for r in adopted if r["case"]=="series_high")
    preferred=next(x for x in supply if x["qualifying_reuse_or_reconfiguration_share_of_additions"]==.15 and x["finished_goods_yield"]==.975)
    virgin=preferred["post_yield_virgin_units_needed"]
    reuse=preferred["literal_seat_additions_or_requalification_per_year"]-virgin
    for price,service in ((325,15),(450,22),(680,35)):
        outlay=virgin*price+reuse*90+high_stock*service
        yield {"annual_post_yield_virgin_units":virgin,"annual_qualified_reissue_or_refits":reuse,
               "active_literal_stock":high_stock,"virgin_delivered_2026_price":price,
               "cost_of_each_reissue_or_refit":90,"annual_service_cost_per_active_unit":service,
               "virgin_and_reissue_gross_cost":virgin*price+reuse*90,"active_service_gross_cost":high_stock*service,
               "annual_full_sponsor_cost_if_free_to_user":outlay,
               "annual_150_dollar_rebate_at_25_percent_of_virgin_sales":round(.25*virgin*150)}


def whole_house_seats():
    for count in (1.65,2.30,3.30):
        for fraction in (.90,.95,1.):
            yield {"assumed_scope_eligible_chairs_per_occupied_household":count,"literal_chair_share_at_2036":fraction,
                   "real_literal_chair_stock_required":round(HOUSEHOLDS*count*fraction)}


def learning():
    for ratio in (.85,.90,.95):
        for million in (1,4,16,64,128):
            yield {"cumulative_qualified_experience_millions":million,"progress_ratio_each_doubling":ratio,
                   "material_and_manufacturing_reference_at_one_million":400,"nonlearning_delivered_floor":170,
                   "illustrative_delivered_cost":round(170+400*ratio**log2(million),2)}


def ownership():
    for price,annual_service in ((250,30),(435,22),(450,40),(635,34),(795,52),(1145,75),(2200,140)):
        for years in (7,10):
            d=.05
            recover=d/(1-(1+d)**(-years))
            annual=price*recover+annual_service
            yield {"delivered_price_real_2026":price,"annual_support_and_maintenance":annual_service,
                   "ownership_duration_years":years,"real_discount_rate":d,"annual_equivalent_cost":round(annual,2),
                   "cost_per_original_occupied_hour_at_1600_hours":round(annual/1600,4)}


def energy():
    for daily in (12,30,60):
        attended_days=240
        awake=attended_days*8
        low=8760-awake
        idle=awake*1.4/1000+low*.2/1000
        motion=daily*attended_days*55*4/3600000
        yield {"powered_hours_per_year":awake,"modeled_daily_loaded_adjustment_count":daily,"idle_energy_kwh":round(idle,6),
               "nominal_response_energy_kwh":round(motion,6),"fit_only_annual_kwh":round(idle+motion,6),
               "fit_only_annual_power_cost_at_18_cents":round((idle+motion)*.18,4),
               "original_100000_qualification_cycles_in_years_of_equivalent_workday_count":round(100000/(attended_days*daily),3),
               "calendar_years_at_same_response_count_every_day":round(100000/(365*daily),3)}


def admissions(offer,case,start,demand):
    h=offer["hardware"]
    active=[0,0]
    experience=0
    funded_additional_slots=0
    for n,(domestic,export) in enumerate(zip(*demand)):
        year=start+n
        qualified=year>=case["physical_ready"]
        made=floor((h["robot_starts"] if qualified else h["manual_starts"])*case["yield"])
        spare=ceil(h["warranty_equivalent_of_opening_stock"]*sum(active))
        cap=min(max(0,made-spare),h["qualified_ship_limit"] if qualified else h["manual_ship_limit"])
        retained=[round(a*(1-case["churn"])) for a in active]
        additions=min(domestic,offer["us_sam"]-retained[0],cap)
        foreign=min(export,offer["export_sam"]-retained[1],cap-additions)
        active=[retained[0]+additions,retained[1]+foreign]
        actual=additions+foreign
        mid_experience=experience+(actual+spare)/2
        learn=case["learning_ratio"]**log2(max(1,mid_experience/1000000))
        experience+=actual+spare
        need_for_additional_slots=max(0,actual+spare-h["manual_ship_limit"])
        new_slots=max(0,need_for_additional_slots-funded_additional_slots) if qualified else 0
        funded_additional_slots+=new_slots
        yield {"year":year,"physical_automation_ready":qualified,"u_s_requested":domestic,"export_requested":export,
               "u_s_delivered":additions,"export_delivered":foreign,"post_yield_capable_units":made,
               "reserved_warranty_unit_equivalents":spare,"accepted_new_outputs":actual,"annual_delivery_cap":cap,
               "material_learning_fraction_from_one_million":round(learn,8),
               "new_additional_qualified_production_slots_funded":new_slots,
               "all_additional_qualified_production_slots_funded":funded_additional_slots,
               "learning_cumulative_global_output_and_reserves":experience}


def cash_projection(offer,case,start,capacity):
    h=offer["hardware"]
    r=case["cost_multiplier"]
    initial=offer["initial_investment"]*r
    npv=cumulative=-initial
    peak=initial
    previous_asset_wc=0.
    terms={**P,"first_year":start}
    new_u=[c["u_s_delivered"] for c in capacity]
    new_x=[c["export_delivered"] for c in capacity]
    for row,c in zip(simulate(terms,offer,case,new_u,new_x),capacity):
        new=c["accepted_new_outputs"]
        reserve=c["reserved_warranty_unit_equivalents"]
        if new+reserve>c["post_yield_capable_units"]:
            raise ValueError("Unfunded product service capacity.")
        share=h["share_of_material_cost_exposed_to_learning"]
        material_each=h["reference_material_before_yield"]*(1-share+share*c["material_learning_fraction_from_one_million"])/case["yield"]
        assembly_each=h["qualified_assembly"] if c["physical_automation_ready"] else h["manual_assembly"]
        manufacture=(new+reserve)*(material_each+assembly_each)*r
        fulfilment=(new+reserve)*h["outbound_and_field_support"]*r
        hardware=(c["u_s_delivered"]+c["export_delivered"]*offer["export_price_fraction"])*h["list_price"]*case["price_multiplier"]
        new_line_capex=c["new_additional_qualified_production_slots_funded"]*h["capital_per_additional_annual_production_slot"]*r
        asset_wc=P["working_capital_fraction_of_revenue"]*hardware
        flow=row["cash_flow_before_tax_debt"]+hardware-manufacture-fulfilment-new_line_capex-(asset_wc-previous_asset_wc)
        previous_asset_wc=asset_wc
        cumulative+=flow
        npv+=flow/(1+P["discount_rate"])**row["operating_year"]
        peak=max(peak,-cumulative)
        yield {**row,"hardware_receipts":round(hardware),"manufacturing_and_reserved_spares":round(manufacture),
               "fulfilment_and_physical_aftercare":round(fulfilment),"additional_manufacturing_equipment_capex":round(new_line_capex),
               "material_per_good_after_yield_and_learning":round(material_each,2),
               "assembly_cost_per_unit":round(assembly_each*r,2),"ending_working_capital":row["ending_working_capital"]+round(asset_wc),
               "cash_flow_before_tax_debt":round(flow),"cumulative_cash_including_year_zero":round(cumulative),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finance():
    cash,cap,summary,markets=[],[],[],[]
    for name,o in P["offers"].items():
        columns=("unit","scope","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        markets.append({"offer":name,**{k:o[k] for k in columns},"first_us_chair_or_module_price":o["hardware"]["list_price"],
                        "annual_support_us_tam_list_value":o["us_tam"]*o["annual_us_fee"]})
        for case,c in P["cases"].items():
            start=o["launch"]+c["delay"]
            target=o["high_target"] if case=="series_high" else None
            delivery=list(admissions(o,c,start,plan_account_sales(o,c,TARGET-start+1,active_target=target)))
            rows=list(cash_projection(o,c,start,delivery))
            label={"offer":name,"case":case}
            cash.extend({**label,**r} for r in rows)
            cap.extend({**label,**r} for r in delivery)
            y=rows[TARGET-start]
            revenue=sum(y[k] for k in ("revenue_us","revenue_non_us","hardware_receipts"))
            total=sum(y[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","manufacturing_and_reserved_spares","fulfilment_and_physical_aftercare","additional_manufacturing_equipment_capex"))
            summary.append({**label,"scope":o["scope"],"launch":start,"u_s_active_2036":y["us_active_end"],"export_active_2036":y["non_us_active_end"],
                            "global_2036_receipts":revenue,"global_2036_cash_and_capital_costs":total,
                            "cumulative_ten_year_additional_manufacturing_equipment_capex":sum(r["additional_manufacturing_equipment_capex"] for r in rows),"global_2036_net_cash":y["cash_flow_before_tax_debt"],
                            "initial_preparation":round(c["cost_multiplier"]*o["initial_investment"]),"peak_financing":rows[-1]["peak_cash_deficit"],
                            "ten_year_npv":rows[-1]["npv_including_year_zero"],"chosen_high_u_s_operator_target":target or "",
                            "high_admission_shortfall":max(0,target-y["us_active_end"]) if target else ""})
    return {"annual_cash":cash,"cash_summary":summary,"manufacturing_capacity":cap,"market_terms":markets}


def outside_supply(adopted,biz):
    high=next(r for r in adopted if r["case"]=="series_high")
    for mode,key in (("functional","functionally_qualified_households"),("literal","fully_reshaping_households")):
        firms=[]
        for x in biz:
            if x["case"]!="series_high" or x["scope"] not in ({"functional","literal"} if mode=="functional" else {"literal"}):
                continue
            o=P["offers"][x["offer"]]
            firms.append(round(x["u_s_active_2036"]*o["verified_home_usage_fraction"]/o["active_seats_per_active_provider_home"]))
        maximum=max(firms)
        for overlap in (0,.18,.35):
            distinct=maximum+round((sum(firms)-maximum)*(1-overlap))
            yield {"scope":mode,"target_unique_occupied_high_homes":high[key],"assumed_overlap_of_smaller_providers":overlap,
                   "modeled_distinct_verified_homes_from_designs":distinct,"additional_verified_homes_required":high[key]-distinct}


def study_budget():
    for phase,item,count,cost in (
        ("engineering","independent physical, structural and safety lab scope across both designs",2,460000),
        ("engineering","representative original durability and acoustic units for two real models",6,158000),
        ("comfort","three paired activity schedules, matched fitting and panel support",144,1650),
        ("field","independent paid original homes with initial and final inspection",36,8200),
        ("field","ordinary occupied episodes, original-use corroboration and privacy",1440,141),
        ("all","data protection, retention, failure and accessibility review",1,705000),
    ):
        yield {"phase":phase,"evidence_item":item,"planned_original_units":count,"real_2026_unit_cost":cost,"budget":count*cost}


def joint(bench_rows,field_rows):
    classes=(
        ("fully_qualified","loaded_literal_reshape","active_vs_locked_pass","two_qualified_independent_offers","all_original_units_quiet_and_durable"),
        ("stiffness_only_is_functional","loaded_independent_stiffness","active_vs_locked_pass","two_qualified_independent_offers","all_original_units_quiet_and_durable"),
        ("good_geometry_is_not_comfort","loaded_literal_reshape","only_support_improves","two_qualified_independent_offers","all_original_units_quiet_and_durable"),
        ("paid_offers_share_ownership","loaded_literal_reshape","active_vs_locked_pass","shared_controlling_manufacturer","all_original_units_quiet_and_durable"),
        ("uninterrupted_durability_fails","loaded_literal_reshape","active_vs_locked_pass","two_qualified_independent_offers","one_unit_replaced_safety_component"),
    )
    b={r["case"]:r for r in bench_rows["bench_scope_gates"]}
    c={r["case"]:r["risk_adjusted_fit_and_comfort_gate_passed"] for r in field_rows["comfort_gates"]}
    f={r["case"]:r["independent_qualified_paid_operation"] for r in field_rows["paid_joint_gates"]}
    q={r["case"]:r["quiet_and_high_duty_extension_pass"] for r in field_rows["quiet_and_durability_gates"]}
    for case,technical,support,paid,life in classes:
        functional=b[technical]["measured_three_zone_loaded_functional_fit"] and c[support] and f[paid]
        yield {"case":case,"technical_functional_gate":b[technical]["measured_three_zone_loaded_functional_fit"],
               "measured_comfort_gate":c[support],"paid_two_offer_gate":f[paid],"main_paid_functional_gate":functional,
               "literal_change_extension":functional and b[technical]["all_three_independent_literal_surfaces_reshape"],
               "quiet_and_high_duty_extension":functional and q[life]}


def main():
    b=bench()
    f=field()
    uptake=adoption()
    money=finance()
    high=list(high_backcast(uptake["adoption"]))
    supply=list(supply_sensitivity(high))
    outputs={**b,**f,**uptake,**money,"joint_qualification":list(joint(b,f)),"source_forecast":list(forecast()),
             "series_high_backcast":high,"production_sensitivity":supply,
             "national_access_funding":list(access_funding(uptake["adoption"],supply)),
             "all_chair_stock_sensitivity":list(whole_house_seats()),"experience_curve":list(learning()),
             "ownership_cost":list(ownership()),"fit_power_and_duty":list(energy()),
             "high_provider_coverage":list(outside_supply(uptake["adoption"],money["cash_summary"])),
             "independent_study_budget":list(study_budget())}
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
