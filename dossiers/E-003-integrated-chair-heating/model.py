"""Source event, confirmed thermal operation, production and finance projections."""

import csv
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
TARGET=P["target"]
FRAME=(("warmer",.35),("mixed",.40),("cooler_or_short_warm_season",.25))
SCOPES=("heat","zoned","dual","chilled")


def forecast():
    states={
        "restricted":(.32,(.79,.72,.63,.20),(.92,.85,.77,.36),(.94,.87,.78,.58,.68,.71,.90),(.985,.94,.88,.72,.77,.80,.96)),
        "central":(.63,(.92,.88,.82,.31),(.995,.96,.94,.59),(.98,.94,.89,.72,.79,.82,.94),(.998,.985,.97,.87,.89,.92,.98)),
        "fast_manufacturing":(.83,(.98,.93,.88,.50),(.999,.99,.98,.79),(.996,.98,.96,.83,.88,.90,.97),(.999,.998,.992,.94,.96,.97,.994)),
    }
    def outcome(cooling,heat):
        c,h_c,p_c,cold=cooling
        technical,benefit,pay,independent,retained,same_chilled,removable=heat
        useful=technical*benefit
        market=useful*pay
        cool=c*h_c*p_c
        chilled=cool*cold
        identity_chilled=retained*same_chilled
        return (
            technical,useful,market,market*independent,market*cool,market*cool*retained,market*chilled*identity_chilled,
            max(0,market+cool-1)*retained,min(market,cool)*retained,
            max(0,market+chilled-1)*identity_chilled,min(market,chilled)*identity_chilled,
            (1-market)*removable,
        )
    labels=("loaded_two_zone_heat","heat_and_comfort","integrated_heat_paid","independent_seat_and_back_controls","national_overlap_with_e002",
            "same_paid_chair_heat_and_cool","same_paid_chair_heat_and_below_ambient","joint_same_heat_cool_lower_fixed_marginals",
            "joint_same_heat_cool_upper_fixed_marginals","joint_same_heat_chilled_lower_fixed_marginals",
            "joint_same_heat_chilled_upper_fixed_marginals","ordered_removable_alternative")
    for case,(w,c0,c1,h0,h1) in states.items():
        x=[a*(1-w)+b*w for a,b in zip(outcome(c0,h0),outcome(c1,h1))]
        yield {"case":case,**dict(zip(labels,(round(z,9) for z in x),strict=True)),
               "integrated_share_ordered_pair":round(x[2]/(x[2]+x[-1]),9)}


def national():
    scenarios={
        "base":((.09,.045,.076,.014),(.18,.082,.061,.007),(.27,.127,.029,.003)),
        "central":((.34,.23,.285,.075),(.47,.34,.245,.053),(.57,.43,.136,.025)),
        "series_high":((.945,.850,.923,.445),(.966,.890,.888,.304),(.973,.925,.788,.161)),
    }
    multiples={"base":(1.06,1.04,1.025,1.01),"central":(1.17,1.13,1.12,1.07),"series_high":(1.52,1.43,1.42,1.19)}
    homes=P["original_occupied_households_2036"]
    frame=[round(homes*w) for _,w in FRAME[:-1]]
    frame.append(homes-sum(frame))
    reference=HERE.parent/"E-002-active-personal-chair-cooling"/"projections"/"adoption_by_exposure.csv"
    with reference.open(newline="") as f:
        comparator={(r["case"],r["scope"],r["exposure_stratum"]):float(r["scope_rate_inside_stratum"]) for r in csv.DictReader(f)}
    overview,detail=[],[]
    for case,rows in scenarios.items():
        for i,scope in enumerate(SCOPES):
            eligible=0
            for (stratum,weight),denom,values in zip(FRAME,frame,rows):
                probability=values[i]
                cold_ceiling=""
                if scope in {"dual","chilled"}:
                    cold_ceiling=comparator[case,("integrated" if scope=="dual" else "true_ac"),stratum]
                    assert probability<=cold_ceiling
                assert values[0]>=max(values[1:]) and values[2]>=values[3]
                count=round(denom*probability)
                eligible+=count
                detail.append({"case":case,"scope":scope,"stratum":stratum,"assumed_scope_weight":weight,
                               "original_occupied_homes":denom,"modeled_household_use":probability,
                               "e002_cooling_scope_household_ceiling":cold_ceiling,"households_with_actually_used_scope":count})
            m=multiples[case][i]
            overview.append({"case":case,"scope":scope,"original_occupied_households":homes,"households_with_measured_scope_expected":eligible,
                             "share_of_households":round(eligible/homes,9),"qualified_units_per_using_household":m,
                             "qualified_chair_stock_in_active_households":round(eligible*m)})
    return overview,detail


def backcast(plan):
    schedule={"heat":(.12,.34,.59,1),"zoned":(.08,.29,.56,1),"dual":(.054,.22,.53,1),"chilled":(.014,.14,.47,1)}
    for row in plan:
        if row["case"]!="series_high":
            continue
        scope=row["scope"]
        for retention in (.94,.97,.985):
            previous=0
            for year,m in zip((2030,2032,2034,2036),schedule[scope]):
                active=round(row["qualified_chair_stock_in_active_households"]*m)
                entering=ceil((active-previous*retention**2)/(1+retention))
                yield {"scope":scope,"annual_retention_in_verified_use":retention,"calendar_year":year,"active_qualified_scope_chairs":active,
                       "annual_additions_or_requalification_of_scope_in_corresponding_two_year_step":entering}
                previous=active


def late_output(backcasts):
    for x in backcasts:
        if x["calendar_year"]!=2036 or x["annual_retention_in_verified_use"]!=.97 or x["scope"]=="zoned":
            continue
        additions=x["annual_additions_or_requalification_of_scope_in_corresponding_two_year_step"]
        for refurbishment in (0,.17,.32):
            for qualified_yield,physical_site in ((.945,900000),(.975,2200000),(.988,4400000)):
                new=ceil(additions*(1-refurbishment))
                starts=ceil(new/qualified_yield)
                yield {"path":x["scope"],"required_late_additions_or_recertified_units":additions,"successful_qualified_reuse_fraction":refurbishment,
                       "required_new_finished_qualified_units":new,"yield":qualified_yield,"new_factory_starts_required":starts,
                       "annual_plant_equivalent_starts":physical_site,"plant_equivalents_required":ceil(starts/physical_site)}


def coverage(national_plan,commercial):
    allowed={"heat":{"heat","zoned","dual","chilled"},"zoned":{"zoned"},"dual":{"dual","chilled"},"chilled":{"chilled"}}
    for row in national_plan:
        if row["case"]!="series_high":
            continue
        scope=row["scope"]
        firm=[]
        for s in commercial:
            if s["case"]=="series_high" and s["scope"] in allowed[scope]:
                p=P["offers"][s["offer"]]
                firm.append(round(s["u_s_paid_stock_on_2036"]*p["qualified_home_use_given_operator_paid_stock"]/p["units_per_qualified_operator_home"]))
        leader=max(firm)
        intended=row["households_with_measured_scope_expected"]
        for duplication in (0,.18,.35):
            verified=leader+round((sum(firm)-leader)*(1-duplication))
            yield {"scope":scope,"national_high_homes":intended,"assumed_overlap_of_remaining_offers_with_main":duplication,
                   "modeled_operator_distinct_qualifying_homes":verified,"additional_qualifying_homes_from_other_sources":intended-verified}


def access_funding(plan,output):
    actual=next(x for x in plan if x["case"]=="series_high" and x["scope"]=="heat")["qualified_chair_stock_in_active_households"]
    p=next(x for x in output if x["path"]=="heat" and x["successful_qualified_reuse_fraction"]==.17 and x["yield"]==.975)
    virgin=p["required_new_finished_qualified_units"]
    reuse=p["required_late_additions_or_recertified_units"]-virgin
    for scope,subassembly,annual in (("incremental_thermal_low",80,8),("incremental_thermal_central",125,12),
                                     ("incremental_thermal_high",180,19),("wholly_sponsored_finished_seat",410,19)):
        yield {"scope":scope,"annual_new_qualified_units":virgin,"annual_requalified_existing_units":reuse,
               "active_integrated_heat_chairs":actual,"outlay_per_new_unit_at_scope":subassembly,
               "requalification_cost_per_existing_unit":38,"annual_paid_service_per_active_heated_chair":annual,
               "annual_sponsor_cash_required_for_equipment_and_service":virgin*subassembly+reuse*38+actual*annual,
               "outlay_if_instead_100_dollar_rebate_on_25_percent_of_new":round(virgin*.25*100)}


def delivery(o,c,launch,requested):
    h=o["hardware"]
    active=[0,0]
    embodied=tooling=0
    for year,(requested_us,requested_export) in enumerate(zip(*requested),launch):
        physical=year>=c["physical_ready"]
        started=h["robotic_factory_starts"] if physical else h["manual_factory_starts"]
        good=floor(started*c["yield"])
        reserve=ceil(sum(active)*h["replacement_equiv_opening_stock_rate"])
        direct=h["qualified_new_delivery_ceiling"] if physical else h["manual_new_delivery_ceiling"]
        available=min(max(0,good-reserve),direct)
        retained=[round(v*(1-c["churn"])) for v in active]
        domestic=min(requested_us,o["us_sam"]-retained[0],available)
        foreign=min(requested_export,o["export_sam"]-retained[1],available-domestic)
        active=[retained[0]+domestic,retained[1]+foreign]
        unit_total=domestic+foreign+reserve
        new_tools=max(0,unit_total-h["manual_new_delivery_ceiling"]-tooling) if physical else 0
        tooling+=new_tools
        material_factor=c["learning"]**log2(max(1,(embodied+unit_total/2)/1_000_000))
        embodied+=unit_total
        yield {"year":year,"physical_automation_ready":physical,"requested_new_us":requested_us,"requested_new_export":requested_export,
               "delivered_us":domestic,"delivered_export":foreign,"post_yield_eligible_output":good,
               "warranty_reserved_output_equivalents":reserve,"new_capacity_after_custody_and_reserves":available,
               "added_tools_measured_by_annual_output":new_tools,"material_experience_multiplier":round(material_factor,8)}


def money(o,c,opening,capacity):
    term={**P,"first_year":opening}
    h=o["hardware"]
    w=c["cost_multiplier"]
    us=[r["delivered_us"] for r in capacity]
    ex=[r["delivered_export"] for r in capacity]
    cash=npv=-o["initial_investment"]*w
    peak=-cash
    prior_wc=0.
    for r,d in zip(simulate(term,o,c,us,ex),capacity):
        new_total=d["delivered_us"]+d["delivered_export"]
        good=d["post_yield_eligible_output"]
        reserve=d["warranty_reserved_output_equivalents"]
        assert new_total+reserve<=good
        materials=h["material"]*(1-h["learning_sensitive_material"]+h["learning_sensitive_material"]*d["material_experience_multiplier"])/c["yield"]
        handling=h["qualified_handling"] if d["physical_automation_ready"] else h["manual_handling"]
        unit_cost=w*(materials+handling+h["outbound_and_recovery"])
        physical_cost=unit_cost*(new_total+reserve)
        hardware=(d["delivered_us"]+d["delivered_export"]*o["export_price_fraction"])*h["price"]*c["price_multiplier"]
        added_tools=d["added_tools_measured_by_annual_output"]*h["capital_per_new_postqual_annual_slot"]*w
        current_hardware_wc=P["working_capital_fraction_of_revenue"]*hardware
        flow=r["cash_flow_before_tax_debt"]+hardware-physical_cost-added_tools-(current_hardware_wc-prior_wc)
        prior_wc=current_hardware_wc
        cash+=flow
        npv+=flow/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-cash)
        yield {**r,"hardware_sale_receipts":round(hardware),"manufacture_delivery_and_reserve_cash":round(physical_cost),
               "fixed_productive_capacity_equipment_capex":round(added_tools),"physical_cost_per_good_before_support":round(unit_cost,3),
               "ending_working_capital":r["ending_working_capital"]+round(current_hardware_wc),"cash_flow_before_tax_debt":round(flow),
               "cumulative_cash_including_year_zero":round(cash),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finances():
    market,capacity,projection,summary=[],[],[],[]
    for name,o in P["offers"].items():
        keys=("unit","scope","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        market.append({"offer":name,**{k:o[k] for k in keys},"first_delivered_us_price":o["hardware"]["price"],
                       "annual_us_support_tam_at_list":o["annual_us_fee"]*o["us_tam"]})
        for label,c in P["cases"].items():
            opened=o["opens"]+c["delay"]
            benchmark=TARGET-opened+1
            high=o["high_target"] if label=="series_high" else None
            cap=list(delivery(o,c,opened,plan_account_sales(o,c,benchmark,active_target=high)))
            year_rows=list(money(o,c,opened,cap))
            labels={"offer":name,"case":label}
            capacity.extend({**labels,**r} for r in cap)
            projection.extend({**labels,**r} for r in year_rows)
            y,last=year_rows[benchmark-1],year_rows[-1]
            gross=sum(y[k] for k in ("revenue_us","revenue_non_us","hardware_sale_receipts"))
            total=sum(y[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","manufacture_delivery_and_reserve_cash",
                                    "fixed_productive_capacity_equipment_capex"))
            summary.append({**labels,"scope":o["scope"],"conditional_opening":opened,"u_s_paid_stock_on_2036":y["us_active_end"],"export_paid_2036":y["non_us_active_end"],
                            "2036_global_receipts":gross,"2036_global_costs":total,"net_cash_flow_in_2036":y["cash_flow_before_tax_debt"],
                            "initial_preparation":round(o["initial_investment"]*c["cost_multiplier"]),"peak_cash_finance":last["peak_cash_deficit"],
                            "ten_paid_year_npv":last["npv_including_year_zero"],"ten_year_postqualification_tooling_capex":sum(x["fixed_productive_capacity_equipment_capex"] for x in year_rows),
                            "selected_series_high_us_target":high or "","high_target_shortfall":max(0,high-y["us_active_end"]) if high else ""})
    return {"cash_summary":summary,"market_terms":market,"annual_cash":projection,"capacity_and_reserves":capacity}


def funded_evidence():
    for phase,task,count,rate in (
        ("bench","loaded both-climate paired calorimetry in two original independent offers",2,293000),
        ("bench","contact limits, power loss, separate settings, washable and unusual loads",13,62400),
        ("human","independently selected original adult assessments for two finished offerings",144,2110),
        ("field","original home paid participants with retention and heat exposure oversight",38,8400),
        ("field","whole original scheduled opportunities, preservation and independent record",912,182),
        ("same_item","selected original serial verification, separate cooling and aftercare",18,15600),
        ("oversight","protection, separate record custodians and independent publication",1,680000),
    ):
        yield {"phase":phase,"evidence_task":task,"units":count,"real_2026_cost_per_unit":rate,"budget":count*rate}


def verdicts(t,f):
    bench={x["case"]:x for x in t["warmth_scope_gates"]}
    people={x["case"]:x["both_cool_climate_comfort_gates_pass"] for x in f["comfort_gates"]}
    paid={x["case"]:x for x in f["paid_conjunction"]}
    identity={x["case"]:x for x in f["same_item_offer_gates"]}
    good="controlled_both_climates"
    qualified="verified_integrated_dual_zone"
    for name,b,h,p in (
        ("qualified_heat",qualified,good,"both_offers_prior_valid_heating"),
        ("combined_same_item",qualified,good,"integrated_heating_with_same_item_cooling"),
        ("same_item_conditioned_air",qualified,good,"same_item_heating_and_true_chilled_air"),
        ("overlapping_calendar_windows_supported",qualified,good,"overlapping_calendar_windows_supported"),
        ("signed_drift_masks_separate_setting", "held_zone_drift_is_masked_by_signed_average",good,"both_offers_prior_valid_heating"),
        ("one_parent",qualified,good,"same_parent_branding"),
        ("comfort_only_in_one_climate",qualified,"20_degree_preference_fails","both_offers_prior_valid_heating"),
        ("short_timer", "short_timer_limits_original_mean",good,"both_offers_prior_valid_heating"),
        ("too_few_same_items",qualified,good,"only_four_original_matches"),
        ("overlap_with_new_configuration",qualified,good,"replayed_configurations_differ"),
        ("separate_cooling_offers",qualified,good,"same_brand_other_offers"),
        ("replacement_cooling_serials",qualified,good,"warm_and_cool_different_items"),
        ("after_cutoff",qualified,good,"cooling_evidence_after_cutoff"),
        ("chiller_misses_delivered_flow",qualified,good,"chiller_has_inadequate_loaded_air"),
        ("independent_removable_alternative",qualified,good,"qualified_removable_two_zone_alternative"),
    ):
        physical=bench[b]["both_loaded_zones_and_whole_body_in_both_climates"]
        repeat=paid[p]["integrated_heat_repeatedly_paid_in_two_offers"]
        heat=physical and people[h] and repeat
        linked=identity.get(p,{})
        yield {"case":name,"independent_warmth":physical,"original_cool_climate_comfort":people[h],
               "original_paid_independent_recurrence":repeat,"integrated_verified_heat":heat,
               "seat_and_back_independent_settings":heat and bench[b]["separately_selectable_both_zones_both_climates"],
               "combined_same_chair_e002_cooling":heat and linked.get("at_least_five_original_items_for_dual_in_each_offer",False),
               "combined_same_chair_real_below_ambient_air":heat and linked.get("at_least_five_original_items_for_true_air_in_each_offer",False),
               "repeated_qualified_removable_alternative":physical and people[h] and paid[p]["removable_heat_repeatedly_paid_in_two_offers"]}


def main():
    t=thermal.fixtures()
    f=field.fixtures()
    plans,detail=national()
    industri=list(backcast(plans))
    output=list(late_output(industri))
    financial=finances()
    tables={**t,**f,**engineering.fixtures(),**financial,"certification_joint":list(verdicts(t,f)),
            "source_forecast":list(forecast()),"household_adoption":plans,"household_by_climate":detail,"high_stock_backcast":industri,
            "high_factory_requirements":output,"provider_home_coverage":list(coverage(plans,financial["cash_summary"])),
            "access_funding":list(access_funding(plans,output)),"independent_evidence_budget":list(funded_evidence())}
    for name,rows in tables.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
