"""Reproduce privacy and physical recall scope, deployment and unit economics."""

import csv
from json import loads
from math import ceil, floor, prod
from pathlib import Path
import sys

import continuity
import field
import profiles


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=loads((HERE/"assumptions.json").read_text())
TARGET=P["first_paid_target"]
FRAME=(("warmer",.35),("mixed",.40),("cooler_or_short_warm_season",.25))
SCOPES=("automatic","private","portable","offline","learned","private_chilled","dynamic_private_chilled")


def earlier_dossier(path,file):
    with (HERE.parent/path/"projections"/(file+".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def forecast():
    sources={
        "restricted":(.32,(.79,.72,.63,.20,.94,.87,.78,.68,.71),(.92,.85,.77,.36,.985,.94,.88,.77,.80),
                      (.65,.54,.34,.28,.43,.71,.45,.81),(.77,.70,.49,.41,.57,.83,.56,.92)),
        "central":(.63,(.92,.88,.82,.31,.98,.94,.89,.79,.82),(.995,.96,.94,.59,.998,.985,.97,.89,.92),
                    (.82,.74,.48,.40,.55,.79,.58,.91),(.93,.87,.65,.58,.72,.90,.68,.96)),
        "fast_manufacturing":(.83,(.98,.93,.88,.50,.996,.98,.96,.88,.90),(.999,.99,.98,.79,.999,.998,.992,.96,.97),
                               (.92,.85,.64,.58,.67,.90,.70,.94),(.98,.95,.84,.78,.89,.97,.82,.985)),
    }
    names=("earlier_exact_heat_and_cooling","automatic_owner_fit_and_thermal","automatic_without_required_private_proof","holder_private",
           "portable_independent","portable_offline","learned_two_years","private_true_chilled","private_true_chilled_and_continuous_fit",
           "ordered_furniture_local_alternative","earlier_physical_without_any_qualified_settings")
    earlier_heat={r["case"]:float(r["same_paid_chair_heat_and_cool"]) for r in earlier_dossier("E-003-integrated-chair-heating","source_forecast")}
    earlier_fit={r["case"]:float(r["main_with_paid_field"]) for r in earlier_dossier("E-001-continuously-adaptive-fit-chair","source_forecast")}
    def outcomes(thermal,gates):
        warmth_cool=prod(thermal[:3])*prod(thermal[4:8])
        warmth_chilled=warmth_cool*thermal[3]*thermal[8]
        recall,protect,portable,learn,offline,hold_chill,fit,local=gates
        a=warmth_cool*recall
        private=a*protect
        on_other=private*portable
        chilled=warmth_chilled*recall*protect*hold_chill
        alt=(warmth_cool-private)*local
        return warmth_cool,a,a-private,private,on_other,on_other*offline,private*learn,chilled,chilled*fit,alt,warmth_cool-private-alt
    for case,(w,t0,t1,g0,g1) in sources.items():
        x=[(1-w)*a+w*b for a,b in zip(outcomes(t0,g0),outcomes(t1,g1),strict=True)]
        assert abs(x[0]-earlier_heat[case])<1e-8 and x[8]<=earlier_fit[case]
        yield {"case":case,**dict(zip(names,(round(a,9) for a in x),strict=True)),
               "cap_earlier_exact_e001_active_paid_fit":earlier_fit[case],
               "private_share_with_ordered_local_comparator":round(x[3]/(x[3]+x[9]),9)}


def adoption():
    cases={
        "base":((.052,.018,.009,.004,.004,.006,.003),(.035,.011,.004,.002,.0025,.003,.0017),(.014,.004,.001,.0005,.0007,.001,.0005)),
        "central":((.233,.146,.078,.048,.061,.042,.024),(.188,.111,.061,.037,.047,.032,.019),(.10,.055,.027,.014,.022,.013,.007)),
        "series_high":((.91,.878,.80,.71,.490,.383,.342),(.865,.830,.747,.687,.450,.269,.235),(.765,.736,.660,.59,.390,.147,.128)),
    }
    heat=earlier_dossier("E-003-integrated-chair-heating","household_by_climate")
    ceilings={(x["case"],x["scope"],x["stratum"]):float(x["modeled_household_use"]) for x in heat}
    n=P["original_occupied_households_2036"]
    homes_by_zone=[round(n*w) for _,w in FRAME[:-1]]
    homes_by_zone.append(n-sum(homes_by_zone))
    multipliers={"base":1.18,"central":1.42,"series_high":1.65}
    plans,detail=[],[]
    for case,profile in cases.items():
        p_factor=multipliers[case]
        for i,scope in enumerate(SCOPES):
            total=0
            for (zone,weight),nh,rates in zip(FRAME,homes_by_zone,profile):
                endpoint=rates[i]
                phys="chilled" if "chilled" in scope else "dual"
                previous=ceilings[case,phys,zone]
                assert endpoint<=previous and rates[0]>=rates[1]>=max(rates[2:])
                assert rates[2]>=rates[3] and rates[5]>=rates[6]
                count=round(nh*endpoint)
                total+=count
                detail.append({"case":case,"scope":scope,"household_climate_group":zone,"planning_group_weight":weight,
                               "original_occupied_homes":nh,"modeled_actual_scope_share":endpoint,
                               "e003_same_chair_physical_scope_upper":previous,"qualified_distinct_homes":count})
            plans.append({"case":case,"scope":scope,"original_occupied_homes":n,"u_s_distinct_qualified_homes":total,
                          "estimated_share_of_all_original_homes":round(total/n,9),"active_holders_per_using_home":p_factor,
                          "u_s_in_scope_active_holders":round(total*p_factor)})
    active_fit={x["case"]:int(x["functionally_qualified_households"]) for x in earlier_dossier("E-001-continuously-adaptive-fit-chair","adoption")}
    assert all(x["u_s_distinct_qualified_homes"]<=active_fit[x["case"]] for x in plans if x["scope"]=="dynamic_private_chilled")
    return plans,detail


def backcast(plans):
    by_scope={x["scope"]:x for x in plans if x["case"]=="series_high"}
    earlier={
        int(row["calendar_year"]):int(row["active_qualified_scope_chairs"])
        for row in earlier_dossier("E-003-integrated-chair-heating","high_stock_backcast")
        if row["scope"]=="dual" and row["annual_retention_in_verified_use"]=="0.97"
    }
    for scope,completion in (
        ("private",(.052,.255,.75,1)),("portable",(.055,.22,.56,1)),("offline",(.026,.18,.49,1)),("learned",(0,.057,.31,1)),
    ):
        for keep in (.85,.92,.97):
            prev=0
            for year,usage in zip((2030,2032,2034,2036),completion):
                count=round(by_scope[scope]["u_s_distinct_qualified_homes"]*usage)
                new=ceil((count-prev*keep**2)/(1+keep))
                holders=round(count*by_scope[scope]["active_holders_per_using_home"])
                assert count<=earlier[year]
                yield {"scope":scope,"prior_scope_annual_retention":keep,"year":year,"original_homes_qualifying":count,
                       "actual_profile_holders_this_scope":holders,"e003_qualified_same_chair_stock_upper":earlier[year],
                       "annual_new_or_reconfirmed_original_homes_over_two_year_step":new}
                prev=count


def learning_cohort_cutoffs(trajectory):
    candidates={r["year"]:r["original_homes_qualifying"] for r in trajectory
                if r["scope"]=="private" and r["prior_scope_annual_retention"]==.92}
    # High-case assumption about early private homes finishing enrollment under the approved learning protocol.
    enrolled_fraction=.90
    for r in trajectory:
        if r["scope"]!="learned" or r["year"]==2030:
            continue
        cutoff=r["year"]-2
        retention=r["prior_scope_annual_retention"]
        target=r["original_homes_qualifying"]
        retained=floor(candidates[cutoff]*enrolled_fraction*retention**2)
        if retention==.92:
            assert retained>=target
        yield {"end_year":r["year"],"last_original_enrollment_year":cutoff,"required_qualified_learned_homes":target,
               "early_owner_private_candidate_homes":candidates[cutoff],"enrolled_fraction_of_eligible_candidates":enrolled_fraction,
               "each_year_longitudinal_retention":retention,
               "minimum_early_candidates_at_stated_enrollment_and_retention":ceil(target/(enrolled_fraction*retention**2)),
               "retained_original_homes_upper_before_benefit_gate":retained,
               "shortfall_before_benefit_gate":max(0,target-retained)}


def nonhome_service_scale(plans):
    count=next(x["u_s_in_scope_active_holders"] for x in plans if x["scope"]=="portable" and x["case"]=="series_high")
    for uses,active_weeks,visits_per_seat in ((.36,40,12),(.70,46,18),(1.20,48,25)):
        total=ceil(uses*active_weeks*count)
        seats=ceil(total/(visits_per_seat*active_weeks))
        for site_size in (8,20,40):
            yield {"portable_holders":count,"assumed_eligible_authenticated_nonhome_uses_per_holder_week":uses,
                   "weeks_with_use":active_weeks,"approved_nonhome_load_per_physical_seat_in_week":visits_per_seat,
                   "annual_independent_nonhome_scoped_uses":total,"eligible_nonhome_seats_required":seats,
                   "average_supported_seats_per_site":site_size,"working_site_equivalents":ceil(seats/site_size)}


def delivery(o,c,opening,desired):
    active=[0,0]
    new_slots_all=0
    h=o.get("hardware")
    for year,(want_us,want_ex) in enumerate(zip(*desired),opening):
        ready=year>=c["physical_ready"]
        kept=[round(x*(1-c["churn"])) for x in active]
        output=spare=new_slots=0
        cap=want_us+want_ex
        if h:
            output=floor(c["device_yield"]*h["qualified_factory_starts" if ready else "ordinary_factory_starts"])
            spare=ceil(h["warranty_output_per_prior_unit"]*sum(active))
            cap=min(h["post_qualification_output_cap" if ready else "conventional_output_cap"],max(0,output-spare))
        u=min(cap,want_us,o["us_sam"]-kept[0])
        x=min(cap-u,want_ex,o["export_sam"]-kept[1])
        if h and ready:
            new_slots=max(0,u+x+spare-h["conventional_output_cap"]-new_slots_all)
            new_slots_all+=new_slots
        active=[kept[0]+u,kept[1]+x]
        yield {"year":year,"physical_capacity_automation_ready":ready,"requested_us_new":want_us,"requested_export_new":want_ex,
               "admitted_us_new":u,"admitted_export_new":x,"eligible_post_yield_device_output":output if h else "",
               "reserved_replacement_devices":spare if h else "","admission_capacity_post_qualification_and_reserve":cap,
               "annual_qualified_physical_slots_added":new_slots}


def cashflow(o,c,opening,deliveries):
    h=o.get("hardware")
    term={**P,"first_year":opening}
    cost_weight=c["cost_multiplier"]
    total=npv=-o["initial_investment"]*cost_weight
    peak=-total
    prior_wc=0.
    u=[r["admitted_us_new"] for r in deliveries]
    e=[r["admitted_export_new"] for r in deliveries]
    for r,d in zip(simulate(term,o,c,u,e),deliveries):
        active_new=d["admitted_us_new"]+d["admitted_export_new"]
        ready=d["physical_capacity_automation_ready"]
        hardware=unit_rates=factory_payment=0.
        if h:
            reserve=d["reserved_replacement_devices"]
            assert active_new+reserve<=d["eligible_post_yield_device_output"]
            hardware=h["installed_sale"]*c["price_multiplier"]*(d["admitted_us_new"]+o["export_price_fraction"]*d["admitted_export_new"])
            handling=h["postqualification_handling"] if ready else h["conventional_handling"]
            unit_rates=(active_new+reserve)*(h["material"]/c["device_yield"]+handling+h["freight_and_returns"])*cost_weight
            factory_payment=h["tooling_calibrated_added_annual_capacity_cost"]*d["annual_qualified_physical_slots_added"]*cost_weight
        human_physical=active_new*o["nonautomated_physical_activation_cost"]*cost_weight if not ready else 0.
        wc=P["working_capital_fraction_of_revenue"]*hardware
        flow=r["cash_flow_before_tax_debt"]+hardware-unit_rates-factory_payment-human_physical-(wc-prior_wc)
        prior_wc=wc
        total+=flow
        npv+=flow/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-total)
        yield {**r,"physical_controller_equipment_receipts":round(hardware),"device_unit_and_reserves_cash":round(unit_rates),
               "additional_factory_equipment_cash":round(factory_payment),"conventionally_performed_physical_intake":round(human_physical),
               "ending_working_capital":r["ending_working_capital"]+round(wc),"cash_flow_before_tax_debt":round(flow),
               "cumulative_cash_including_year_zero":round(total),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finance():
    annual,summaries,markets,capacity=[],[],[],[]
    for offer,o in P["offers"].items():
        keys=("scope","unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        markets.append({"offer":offer,**{k:o[k] for k in keys},"annual_addr_us_at_list":o["us_tam"]*o["annual_us_fee"],
                        "hardware_installation_charge":o.get("hardware",{}).get("installed_sale",0)})
        for case,c in P["cases"].items():
            opening=o["launch"]+c["delay"]
            high=o["selected_high_us_active"] if case=="series_high" else None
            t=TARGET-opening+1
            adm=list(delivery(o,c,opening,plan_account_sales(o,c,t,active_target=high)))
            trajectory=list(cashflow(o,c,opening,adm))
            key={"offer":offer,"case":case}
            annual.extend({**key,**r} for r in trajectory)
            capacity.extend({**key,**r} for r in adm)
            y=trajectory[t-1]
            revenue=sum(y[k] for k in ("revenue_us","revenue_non_us","physical_controller_equipment_receipts"))
            cost=sum(y[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","device_unit_and_reserves_cash",
                                    "additional_factory_equipment_cash","conventionally_performed_physical_intake"))
            summaries.append({**key,"scope":o["scope"],"first_qualified_sales_year":opening,"u_s_active_2036":y["us_active_end"],
                             "other_active_2036":y["non_us_active_end"],"2036_global_receipts":revenue,
                             "2036_global_opex_capex_excluding_net_working_capital":cost,"2036_global_net_cash":y["cash_flow_before_tax_debt"],
                             "preparation_capital":round(o["initial_investment"]*c["cost_multiplier"]),
                             "peak_capital_required":trajectory[-1]["peak_cash_deficit"],"ten_year_npv":trajectory[-1]["npv_including_year_zero"],
                             "high_commercial_2036_target":high or "","high_target_shortfall":max(0,high-y["us_active_end"]) if high else ""})
    return {"annual_cash":annual,"cash_summary":summaries,"market_terms":markets,"physical_delivery_and_reserves":capacity}


def remaining_providers(plans,business):
    high={r["scope"]:r for r in plans if r["case"]=="series_high"}
    for scope,allowed in (("private",{"owner","portable","controller"}),("portable",{"portable"})):
        n=high[scope]["u_s_distinct_qualified_homes"]
        counts=[]
        for r in business:
            if r["case"]=="series_high" and r["scope"] in allowed:
                o=P["offers"][r["offer"]]
                counts.append(round(r["u_s_active_2036"]*o["fraction_of_paid_qualifies_for_exact_use"]/o["units_per_counted_original_active_home"]))
        leader=max(counts)
        for overlap in (0,.20,.35):
            covered=leader+round((sum(counts)-leader)*(1-overlap))
            yield {"path":scope,"series_high_distinct_scoped_homes":n,"duplicates_assumed_in_other_providers":overlap,
                   "eligible_homes_supplied_by_proposed_businesses":covered,"verified_households_needed_from_other_channels":n-covered}


def sponsor_options(plans,trajectory):
    high=next(x for x in plans if x["case"]=="series_high" and x["scope"]=="private")
    late=next(x for x in trajectory if x["year"]==TARGET and x["scope"]=="private" and x["prior_scope_annual_retention"]==.92)
    active=high["u_s_in_scope_active_holders"]
    adds=late["annual_new_or_reconfirmed_original_homes_over_two_year_step"]
    for enrollment,support in ((5,3),(12,8),(28,17)):
        yield {"original_active_holders_supported_at_series_high":active,"late_annual_new_or_reconfirmed_households":adds,
               "assumed_single_implementation_cost_per_original_home":enrollment,"annual_support_cost_per_eligible_holder":support,
               "household_configuration_outlay_real_2026":enrollment*adds,"active_holder_operation_total_real_2026":active*support,
               "total_year_real_2026_if_supported_without_direct_charge":adds*enrollment+active*support}


def study_budget():
    for phase,task,count,unit in (
        ("home","two independent original product evaluation and household environment scopes",2,345000),
        ("home","controlled first trials and independently instrumented original occupied households",48,12800),
        ("privacy","receipt scope, dispute routes, tests and independent failed-observation samples",3400,216),
        ("portability","maker and nonhome integration plus independent evaluation",8,142000),
        ("learning","original two-year households consenting to repeated holds and original outcome collection",80,18200),
        ("continuity","independently supervised quarterly cold boot, denial, recovery and inventory",10,83000),
        ("governance","independent consenting access, archival evidence and publication",1,795000),
    ):
        yield {"phase":phase,"evidence_task":task,"initial_original_units":count,"unit_real_2026":unit,"budget":count*unit}


def scope_combinations(recall, outages, learning):
    thermal={r["case"]:r for r in earlier_dossier("E-003-integrated-chair-heating","certification_joint")}
    fit={r["case"]:r for r in earlier_dossier("E-001-continuously-adaptive-fit-chair","joint_qualification")}
    home={r["case"]:r for r in recall}
    outage={r["case"]:r["qualified_offline_scope"] for r in outages}
    learned={r["case"]:r["two_year_independent_learning_gate"] for r in learning}
    for case,home_key,portable_key,outage_key,learn_key,thermal_key,fit_key,thermal_serial,fit_serial in (
        ("all_scopes_same_items","owned_home_operates","same_two_offers_privately_portable","authorized_cold_start_local_scope",
         "verified_two_year_benefit","same_item_conditioned_air","fully_qualified",True,True),
        ("host_receipts_retain_usable_settings","correct_recall_but_usable_host_copy","same_two_offers_privately_portable",
         "authorized_cold_start_local_scope","verified_two_year_benefit","same_item_conditioned_air","fully_qualified",True,True),
        ("fit_target_wrong_at_second_site","owned_home_operates","normalized_copy_changes_physical_result",
         "authorized_cold_start_local_scope","verified_two_year_benefit","same_item_conditioned_air","fully_qualified",True,True),
        ("local_revocation_runs_late","owned_home_operates","same_two_offers_privately_portable","late_local_deny_reaches_actuator",
         "verified_two_year_benefit","same_item_conditioned_air","fully_qualified",True,True),
        ("learning_cohort_unstable","owned_home_operates","same_two_offers_privately_portable","authorized_cold_start_local_scope",
         "positive_point_but_cluster_uncertainty","same_item_conditioned_air","fully_qualified",True,True),
        ("active_cooling_without_below_ambient_air","owned_home_operates","same_two_offers_privately_portable",
         "authorized_cold_start_local_scope","verified_two_year_benefit","combined_same_item","fully_qualified",True,True),
        ("strong_cooling_on_another_serial","owned_home_operates","same_two_offers_privately_portable",
         "authorized_cold_start_local_scope","verified_two_year_benefit","same_item_conditioned_air","fully_qualified",False,True),
        ("loaded_three_zone_fit_on_different_serial","owned_home_operates","same_two_offers_privately_portable",
         "authorized_cold_start_local_scope","verified_two_year_benefit","same_item_conditioned_air","fully_qualified",True,False),
        ("fit_hardware_lacks_comparative_comfort","owned_home_operates","same_two_offers_privately_portable",
         "authorized_cold_start_local_scope","verified_two_year_benefit","same_item_conditioned_air","good_geometry_is_not_comfort",True,True),
    ):
        original_serials=("original-maker-A-003","original-maker-B-004")
        thermal_serials=original_serials if thermal_serial else ("other-A-031",original_serials[1])
        fit_serials=original_serials if fit_serial else (original_serials[0],"other-B-041")
        private=home[home_key]["has_owner_private_qualified_recall"]
        portable=private and home[portable_key]["has_independent_portability_with_prerequisite_home_scope"]
        chilled=private and original_serials==thermal_serials and thermal[thermal_key]["combined_same_chair_real_below_ambient_air"]=="True"
        continuous=chilled and original_serials==fit_serials and fit[fit_key]["main_paid_functional_gate"]=="True"
        yield {"case":case,"original_serials_in_both_qualified_offers":" | ".join(original_serials),
               "chilled_serials":" | ".join(thermal_serials),"continuous_fit_serials":" | ".join(fit_serials),
               "verified_home_recall":home[home_key]["has_home_recall"],"holder_private":private,"portable":portable,
               "portable_through_wan_interruption":portable and outage[outage_key],"learned_two_year_benefit":private and learned[learn_key],
               "private_below_ambient":chilled,"private_below_ambient_and_continuous_fit":continuous}


def main():
    plans,by_zone=adoption()
    high=list(backcast(plans))
    offers=finance()
    all_rows={**profiles.fixtures(),**field.fixtures(),**continuity.fixtures(),**offers,
              "source_forecast":list(forecast()),"household_adoption":plans,"by_climate":by_zone,"high_by_year":high,
              "learning_cohort_cutoffs":list(learning_cohort_cutoffs(high)),"nonhome_capacity":list(nonhome_service_scale(plans)),
              "verified_other_provider_supply":list(remaining_providers(plans,offers["cash_summary"])),
              "optional_sponsor_program":list(sponsor_options(plans,high)),"independent_study_funding":list(study_budget())}
    all_rows["serial_bound_scope_combinations"]=list(scope_combinations(
        all_rows["joint_field_scopes"],all_rows["offline_original_scopes"],all_rows["heldout_learning_gates"]))
    for name,rows in all_rows.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
