"""Reproduce occupied cooling adjudication, deployment backcasts and business cases."""

from json import loads
from math import ceil, floor, log2
from pathlib import Path
import sys

import engineering
import field
import thermal


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=loads((HERE/"assumptions.json").read_text())
START,TARGET=P["calendar_start"],P["target"]
FRAMES=(("warmer",.35),("mixed",.40),("cooler_or_short_warm_season",.25))
SCOPES=("integrated","combined","true_ac","vapor")


def forecast():
    inputs={
        "restricted":(.32,(.79,.72,.63,.20,.14,.31,.57,.91,.68),(.92,.85,.77,.36,.25,.50,.71,.95,.80)),
        "central":(.63,(.92,.88,.82,.31,.19,.44,.65,.94,.76),(.995,.96,.94,.59,.36,.64,.78,.98,.87)),
        "fast_manufacturing":(.83,(.98,.93,.88,.50,.32,.57,.77,.96,.85),(.999,.99,.98,.79,.53,.77,.89,.99,.94)),
    }
    def state(bench,comfort,paid,below,vapor,pcm,both,fan,external):
        human=bench*comfort
        served=human*paid
        air=served*below
        store=served*pcm
        return bench,human,served,air,air*vapor,store,store*both,(1-served)*fan,(1-air)*external
    keys=("bench","physical_and_human","integrated_and_paid","integrated_below_ambient","integrated_vapor_compression",
          "qualified_finite_phase_change","forced_perforated_air_and_pcm","ordered_task_fan","ordered_separate_conditioned_air")
    for case,(probability,base,enable) in inputs.items():
        rates=[(1-probability)*a+probability*b for a,b in zip(state(*base),state(*enable))]
        yield {"case":case,**dict(zip(keys,(round(z,9) for z in rates))),
               "integrated_share_pair_with_separate_fan":round(rates[2]/(rates[2]+rates[7]),9),
               "integrated_below_ambient_share_pair_with_separate_air":round(rates[3]/(rates[3]+rates[8]),9)}


def adoption():
    cases={
        "base":((.15,.022,.031,.005),(.083,.011,.015,.003),(.041,.005,.006,.001)),
        "central":((.47,.188,.12,.031),(.32,.123,.075,.014),(.18,.057,.036,.006)),
        "series_high":((.958,.900,.48,.085),(.915,.855,.33,.057),(.830,.775,.18,.038)),
    }
    multiples={"base":(1.06,1.02,1.03,1.0),"central":(1.15,1.13,1.09,1.03),"series_high":(1.54,1.42,1.22,1.08)}
    population=P["original_households_2036"]
    frame_n=[round(population*w) for _,w in FRAMES[:-1]]
    frame_n.append(population-sum(frame_n))
    timing,details=[],[]
    for case,slices in cases.items():
        for j,scope in enumerate(SCOPES):
            total=0
            for (zone,weight),households,probabilities in zip(FRAMES,frame_n,slices):
                eligible=round(households*probabilities[j])
                total+=eligible
                details.append({"case":case,"scope":scope,"exposure_stratum":zone,"assumed_household_weight":weight,
                                "original_households":households,"scope_rate_inside_stratum":probabilities[j],
                                "households_in_regular_qualified_scope":eligible})
            timing.append({"case":case,"scope":scope,"original_national_occupied_homes":population,
                           "modeled_original_homes_with_qualifying_use":total,"household_use_share":round(total/population,9),
                           "qualifying_same_scope_chairs_per_active_home":multiples[case][j],"active_in_home_units":round(total*multiples[case][j])})
    return timing,details


def backcast(timing):
    for a in timing:
        if a["case"]!="series_high":
            continue
        scope=a["scope"]
        fractions={"integrated":(.09,.24,.54,1),"combined":(.05,.18,.49,1),"true_ac":(.018,.15,.48,1),"vapor":(0,.045,.27,1)}
        for retained in (.94,.97,.985):
            prior=0
            for year,f in zip((2030,2032,2034,2036),fractions[scope]):
                scheduled=round(a["active_in_home_units"]*f)
                new=ceil((scheduled-prior*retained**2)/(1+retained))
                yield {"scope":scope,"annual_qualifying_in_use_retention":retained,"year":year,
                       "verified_active_unit_stock_target":scheduled,"new_or_restored_active_unit_additions_per_year_over_two_year_step":new}
                prior=scheduled


def national_capacity(stages):
    for a in stages:
        if a["annual_qualifying_in_use_retention"]!=.97 or a["year"]!=TARGET or a["scope"]=="integrated":
            continue
        n=a["new_or_restored_active_unit_additions_per_year_over_two_year_step"]
        for reused in (.0,.15,.30):
            for output_yield,facility in ((.94,850000),(.97,1800000),(.985,4200000)):
                virgin=ceil(n*(1-reused))
                starts=ceil(virgin/output_yield)
                yield {"path":a["scope"],"annual_required_additions_at_end_of_high":n,"reuse_of_qualified_existing_units":reused,
                       "new_verified_units":virgin,"post_yield_rate":output_yield,"new_factory_starts":starts,
                       "annual_equivalent_factory_throughput_in_starts":facility,"minimum_factory_equivalents":ceil(starts/facility)}


def access_cost(plan,stages):
    combo=next(r for r in plan if r["case"]=="series_high" and r["scope"]=="combined")["active_in_home_units"]
    cap=next(r for r in stages if r["scope"]=="combined" and r["year"]==TARGET and r["annual_qualifying_in_use_retention"]==.97)
    need=cap["new_or_restored_active_unit_additions_per_year_over_two_year_step"]
    virgin=ceil(need*.85)
    for unit,service in ((280,15),(430,24),(680,39)):
        maintenance=combo*service
        total=virgin*unit+(need-virgin)*82+maintenance
        yield {"virgin_delivered_units_in_late_high":virgin,"paid_recertified_or_refurbed_outputs":need-virgin,"initial_unit_outlay":unit,
               "optional_full_annual_service_per_active_unit":service,"combined_active_units":combo,"modeled_annual_cost_per_refurb":82,
               "annual_gross_outlay_if_all_new_and_maintenance_sponsored":total,"targeted_120_dollar_rebate_on_quarter_of_new":round(virgin*.25*120)}


def lifetime_consumer_equivalent():
    fan=4.8*6*220/1000
    values=(fan,fan+47*220/1000,(30/.8+10)*6*220/1000,(30/1.7+10)*6*220/1000,fan,(30/1.7+10)*6*220/1000)
    for (name,o),power in zip(P["offers"].items(),values):
        base_furniture=320 if name.startswith(("matched_","separately_")) else 0
        purchase=o["hardware"]["initial_price"]+base_furniture
        r=.05
        annual=purchase*r/(1-(1+r)**-7)+o["annual_us_fee"]+.18*power
        yield {"offer":name,"financed_years":7,"purchase_and_needed_base_chair_equivalent":purchase,
               "annual_support_at_list":o["annual_us_fee"],"annual_electricity_kwh":round(power,4),
               "annual_equivalent_including_electricity_at_18c":round(annual,2)}


def limited_sales(o,c,launch,desired):
    h=o["hardware"]
    active=[0,0]
    ready_lifetime=experience=0
    for year,(us_plan,ex_plan) in enumerate(zip(*desired),START):
        opened=year>=launch
        qualified=opened and year>=c["physical_ready"]
        kept=[round(a*(1-c["churn"])) for a in active]
        gross=h["qualified_starts"] if qualified else h["manual_starts"]
        stock=floor(gross*c["yield"]) if opened else 0
        made_spares=ceil(sum(active)*h["annual_warranty_replacements_per_opening_stock"])
        cap=0
        if opened:
            cap=min(stock-made_spares,h["qualified_certified_output"] if qualified else h["manual_certified_output"])
        assert cap>=0
        domestic=min(us_plan,o["us_sam"]-kept[0],cap)
        other=min(ex_plan,o["export_sam"]-kept[1],cap-domestic)
        active=[kept[0]+domestic,kept[1]+other]
        actual=domestic+other
        need=actual+made_spares
        new_slots=max(0,need-h["manual_certified_output"]-ready_lifetime) if qualified else 0
        ready_lifetime+=new_slots
        factor=c["learning_ratio"]**log2(max(1,(experience+need/2)/1_000_000))
        experience+=need
        yield {"year":year,"paid_scope_open":opened,"physical_automation_ready":qualified,
               "requested_u_s_new":us_plan,"requested_export_new":ex_plan,"admitted_u_s_new":domestic,"admitted_export_new":other,
               "post_yield_qualified_supply":stock,"reserved_replacement_unit_equivalents":made_spares,"deliverable_new_capacity":cap,
               "new_units_shipped":actual,"incremental_qualified_slots_financed":new_slots,"cumulative_qualified_expansion_slots":ready_lifetime,
               "start_weight_applied_to_learnable_component":round(factor,8)}


def finances(o,c,opening,capacity):
    cost=c["cost_multiplier"]
    h=o["hardware"]
    terms={**P,"first_year":START,"operating_years":len(capacity)}
    current=npv=-o["initial_investment"]*cost
    peak=-current
    previous_wc=0.
    us=[k["admitted_u_s_new"] for k in capacity]
    ex=[k["admitted_export_new"] for k in capacity]
    for a,b in zip(simulate(terms,o,c,us,ex),capacity):
        y=b["year"]
        unit_price=h["initial_price"]*c["price_multiplier"]
        revenue=unit_price*(b["admitted_u_s_new"]+b["admitted_export_new"]*o["export_price_fraction"])
        share=h["material_cost_share_learning"]
        material_each=h["reference_material"]*(1-share+share*b["start_weight_applied_to_learnable_component"])/c["yield"]
        assembly=h["qualified_handling"] if b["physical_automation_ready"] else h["conventional_handling"]
        unit_cost=(material_each+assembly+h["delivery_and_recovery_unit_cost"])*cost
        material_cost=unit_cost*(b["new_units_shipped"]+b["reserved_replacement_unit_equivalents"])
        extra_factory=h["expansion_capital_per_added_slot"]*b["incremental_qualified_slots_financed"]*cost
        fixed=o["first_year_fixed_opex"]*cost*((1+o["fixed_opex_annual_growth"])**(y-opening)
                                                if b["paid_scope_open"] else P["nonoperating_share_of_first_year_overhead"])
        wc=P["working_capital_fraction_of_revenue"]*revenue
        cash=a["cash_flow_before_tax_debt"]+a["fixed_cash_opex"]-fixed+revenue-material_cost-extra_factory-(wc-previous_wc)
        previous_wc=wc
        current+=cash
        npv+=cash/(1+P["discount_rate"])**a["operating_year"]
        peak=max(peak,-current)
        yield {**a,"fixed_cash_opex":round(fixed),"qualified_paid_year_index":y-opening+1 if b["paid_scope_open"] else "",
               "hardware_receipts":round(revenue),"factory_delivery_and_replacement_cash":round(material_cost),
               "qualified_factory_expansion_capex":round(extra_factory),"real_complete_unit_cash_cost":round(unit_cost,2),
               "ending_working_capital":a["ending_working_capital"]+round(wc),"cash_flow_before_tax_debt":round(cash),
               "cumulative_cash_including_year_zero":round(current),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def business():
    cash,cap,summary,markets=[],[],[],[]
    for name,o in P["offers"].items():
        columns=("unit","scope","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        markets.append({"offer":name,**{k:o[k] for k in columns},"initial_us_purchase_price":o["hardware"]["initial_price"],
                        "us_recurring_tam_at_list":o["us_tam"]*o["annual_us_fee"]})
        for label,c in P["cases"].items():
            opening=o.get("opens_by_case",{}).get(label,o["opens"]+c["delay"])
            high=o["high_target"] if label=="series_high" else None
            ramp={**o,"central_us_new":[0]*(opening-START)+o["central_us_new"],
                  "export_open_year":opening-START+o["export_open_year"]}
            capacity=list(limited_sales(o,c,opening,plan_account_sales(ramp,c,TARGET-START+1,active_target=high)))
            results=list(finances(o,c,opening,capacity))
            terms={"offer":name,"case":label}
            cash.extend({**terms,**r} for r in results)
            cap.extend({**terms,**r} for r in capacity)
            r=results[TARGET-START]
            receipts=sum(r[k] for k in ("revenue_us","revenue_non_us","hardware_receipts"))
            operating_cost=sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","factory_delivery_and_replacement_cash","qualified_factory_expansion_capex"))
            summary.append({**terms,"scope":o["scope"],"conditional_opening":opening,
                            "u_s_paid_2036":r["us_active_end"],"export_paid_2036":r["non_us_active_end"],
                            "2036_global_receipts":receipts,"2036_global_cash_and_capital_costs":operating_cost,
                            "2036_global_operating_cash":r["cash_flow_before_tax_debt"],
                            "peak_funding":results[-1]["peak_cash_deficit"],
                            "ten_paid_year_npv_including_preopen":results[-1]["npv_including_year_zero"],
                            "total_scaling_equipment_capex":sum(x["qualified_factory_expansion_capex"] for x in results),
                            "chosen_u_s_high_target":high or "","high_target_shortfall":max(0,high-r["us_active_end"]) if high else ""})
    return {"annual_cash":cash,"manufacturing_delivery":cap,"cash_summary":summary,"market_terms":markets}


def third_party_supply(summary,planning):
    families={"integrated":{"integrated","combined","true_ac","vapor"},"combined":{"combined"},
              "true_ac":{"true_ac","vapor"},"vapor":{"vapor"}}
    for scope,allowed in families.items():
        r=next(a for a in planning if a["case"]=="series_high" and a["scope"]==scope)
        target=r["modeled_original_homes_with_qualifying_use"]
        counts=[]
        for row in summary:
            if row["case"]=="series_high" and row["scope"] in allowed:
                o=P["offers"][row["offer"]]
                counts.append(round(row["u_s_paid_2036"]*o["regular_scope_fraction_of_paid_stock"]/o["quantity_per_distinct_original_active_home"]))
        max_count=max(counts)
        for duplicate in (0,.20,.35):
            covered=max_count+round((sum(counts)-max_count)*(1-duplicate))
            yield {"path":scope,"series_high_active_homes":target,"assumed_duplicate_share_of_other_operators":duplicate,
                   "qualified_distinct_active_homes_across_modeled_business_cases":covered,"additional_households_other_supply_must_cover":max(0,target-covered)}


def vapor_price_sensitivity(cash):
    o=P["offers"]["integrated_vapor_compression"]
    for tag in ("base","central","series_high","condensation_safety_and_retail_downside"):
        c=P["cases"][tag]
        list_in_case=o["hardware"]["initial_price"]*c["price_multiplier"]
        rows=[r for r in cash if r["offer"]=="integrated_vapor_compression" and r["case"]==tag]
        prior=response=0.
        for row in rows:
            sold_equivalent=row["hardware_receipts"]/list_in_case
            term=sold_equivalent-P["working_capital_fraction_of_revenue"]*(sold_equivalent-prior)
            response+=term/(1+P["discount_rate"])**row["operating_year"]
            prior=sold_equivalent
        change=-rows[-1]["npv_including_year_zero"]/response
        yield {"case":tag,"real_modeled_initial_u_s_price":round(list_in_case,2),
               "signed_price_change_for_fixed_demand_to_clear":round(change,2),
               "zero_npv_delivered_price_at_fixed_volume_and_cost":round(list_in_case+change,2)}


def costs():
    for phase,item,count,unit in (
        ("thermal","independent controlled two-offer calorimetry and adaptive seat geometry",2,396000),
        ("thermal","flow, reset, intermittent duty, condensation and on-body air scope",12,41000),
        ("human","consented paired climate occupancy across actual offers",144,2350),
        ("field","warm-climate original paid-home full study with records",42,9600),
        ("field","original paid 60-minute events, independent audit and scope records",1008,177),
        ("independent","safety, user protection, orthogonal retained conditions and publication",1,840000),
    ):
        yield {"phase":phase,"evidence_activity":item,"planned_original_units":count,"per_unit_real_2026":unit,"budget":count*unit}


def certification(t,h):
    physical={r["case"]:r for r in t["thermal_scope_gates"]}
    clinical={r["case"]:r["can_score_both_original_climates"] for r in h["paired_human_gates"]}
    field_rows={r["case"]:r for r in h["home_joint_gates"]}
    for case,bench,hum,home in (
        ("only_integrated_ventilation","integrated_fan_with_net_occupant_effect","independent_both_climates","two_independent_integrated_offers"),
        ("canon_combined_fan_pcm","forced_air_and_latent_storage_together","independent_both_climates","conditions_pass_same_window_latent_pair"),
        ("true_conditioned_air_tec","independent_thermoelectric_below_ambient","independent_both_climates","two_independent_below_ambient_offers"),
        ("qualified_vapor_loop","verified_vapor_compression","independent_both_climates","two_independent_vapor_compression_offers"),
        ("warm_humid_people_do_not_benefit","independent_thermoelectric_below_ambient","warm_humid_discomfort","two_independent_below_ambient_offers"),
        ("separate_fan_equivalent","separate_task_fan","modest_gain_positive_bound","two_independent_separate_fans"),
        ("plain_latent_route","latent_storage_without_contact_layer_air","independent_both_climates","conditions_pass_latent_storage_without_perforated_air"),
        ("room_module_external_equivalent","separate_task_air_module","modest_gain_positive_bound","two_independent_separated_alternatives"),
        ("single_parent_cannot_supply_two","integrated_fan_with_net_occupant_effect","independent_both_climates","one_supplier_two_relabels"),
        ("cold_wall_but_flow_inadequate","nominal_cold_coil_low_delivered_flow","independent_both_climates","two_independent_below_ambient_offers"),
        ("latent_service_claim_without_reset","latent_material_reset_is_not_witnessed","independent_both_climates","conditions_pass_same_window_latent_pair"),
    ):
        b=physical[bench]
        adult=clinical[hum]
        f=field_rows[home]
        main=b["integrated_physical_cooling_both_climates"] and adult and f["pass_integrated_core"]
        true_air=main and b["integrated_true_air_conditioning_both_climates"] and f["pass_integrated_air"]
        yield {"case":case,"paired_comfort_qualifies":adult,"paid_home_core":f["pass_integrated_core"],
               "integrated_physical_and_human_and_paid":main,"verified_integrated_load_side_cold_air":true_air,
               "strict_vapor_compression_and_paid":true_air and b["integrated_vapor_compression_both_climates"] and f["pass_integrated_vapor"],
               "qualified_integrated_latent_storage_and_paid":main and b["independently_verified_latent_storage_bench_both_climates"] and f["pass_integrated_latent"],
               "same_run_perforated_air_plus_storage_and_paid":main and b["integrated_airflow_and_latent_in_same_original_both_climates"] and f["pass_integrated_canon_latent_pair"],
               "separately_placed_paid_fan_alternative":adult and b["loaded_physical_effect_supported_both_climates"] and f["pass_separate_ventilation_equivalent"],
               "separately_placed_paid_conditioned_air_alternative":adult and b["measured_subambient_air_with_full_flow_and_heat_effect_both_climates"] and f["pass_separate_air_equivalent"]}


def main():
    t=thermal.fixtures()
    h=field.fixtures()
    uptake,detail=adoption()
    steps=list(backcast(uptake))
    business_outputs=business()
    collective={**t,**h,**engineering.fixtures(),**business_outputs,"joint_certification":list(certification(t,h)),
                "source_forecast":list(forecast()),"household_adoption":uptake,"adoption_by_exposure":detail,
                "high_scope_backcast":steps,"national_capacity_requirements":list(national_capacity(steps)),
                "sponsor_funding":list(access_cost(uptake,steps)),"buyer_cost_sensitivity":list(lifetime_consumer_equivalent()),"provider_coverage":list(third_party_supply(business_outputs["cash_summary"],uptake)),
                "integrated_compression_price_boundary":list(vapor_price_sensitivity(business_outputs["annual_cash"])),
                "independent_study_funding":list(costs())}
    for name,rows in collective.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
