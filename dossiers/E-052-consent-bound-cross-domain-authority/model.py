"""Reproducible planning and synthetic read-only field evidence for E-052."""

from json import loads
from math import ceil, floor, prod
from pathlib import Path
import sys

from assurance import assurance, exact_upper
from field import fixtures


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=loads((HERE/"assumptions.json").read_text())
TARGET=P["target_year"]


def forecast():
    assumptions={
        "restricted":(.86,.57,.34,.28,.31,.58,.47,.84,.64),
        "central":(.963,.79,.58,.48,.53,.77,.71,.94,.81),
        "rapid":(.992,.92,.82,.76,.79,.91,.87,.976,.91),
    }
    for case,(one,two,three,governed,worn,durable,transfer_given_worn,local,device) in assumptions.items():
        all_three=one*two*three
        main=all_three*governed
        local_alternative=(1-main)*local
        device_alternative=(1-main-local_alternative)*device
        yield {"case":case,"in_one_domain":one,"in_two_domains":round(one*two,8),"all_three_endpoints":round(all_three,8),
               "main_body_verified_and_recovery":round(main,8),"with_wearable":round(main*worn,8),
               "with_durable_transfer":round(main*durable,8),"joint_body_worn_and_durable_transfer":round(main*worn*transfer_given_worn,8),
               "ordered_independent_sector_alternative":round(local_alternative,8),"ordered_device_federation":round(device_alternative,8),
               "main_share_of_ordered_paths":round(main/(main+local_alternative+device_alternative),8)}


def planning():
    params={
        "base":(.15,.07,.12,.02,0,22000,10800,0),
        "central":(.39,.115,.165,.0535,0,59700,28100,0),
        "series_high":(.75,.20,.15,.204,1,104400,58300,1/12),
    }
    frame=P["candidate_three_domain_groups"]
    for case,(fund,sites,same,audit,anchor,local,device,strict_fraction) in params.items():
        modeled=round(frame*prod((fund,sites,same,audit)))
        strict=round(modeled*strict_fraction)
        assert anchor<=strict<=modeled
        yield {"case":case,"potential_groups_with_plausible_legitimate_private_three_domain_roles":frame,
               "chooses_and_funds_live_screen":fund,"six_authorities_and_terminals_given_funded":sites,
               "same_original_people_and_emergency_readiness_given_sites":same,"complete_independent_proof_given_prequalification":audit,
               "all_three_verified_body_present_programs":modeled,"body_worn_plus_lawful_transfer_programs":strict,
               "depicted_anchor_programs":anchor,"institutions_using_matched_sector_option":local,"institutions_using_device_federation":device,
               "distinct_original_adults_minimum_if_programs_disjoint":10*modeled,"separately_governed_sites_minimum_if_disjoint":6*modeled}


def modeled_backcast(scopes):
    high=next(r for r in scopes if r["case"]=="series_high")
    for year,groups,founder in ((2030,0,0),(2032,2,0),(2034,5,0),(2036,high["all_three_verified_body_present_programs"],high["depicted_anchor_programs"])):
        yield {"year":year,"high_verified_broad_lawful_programs":groups,"founder_like_exact_bounded_programs":founder,
               "independent_terminal_authorities_if_no_reuse":groups*6,"minimum_original_active_people_if_disjoint":groups*10,
               "minimum_routine_authorized_originals_all_programs":groups*3*30,
               "minimum_controlled_negatives_and_emergency_trials_all_programs":groups*3*70,
               "minimum_verified_durable_cross_domain_transfers":founder*10}


def reliability():
    for people in (2,3):
        for common in (0,.016,.035,.057):
            for individual in (.96,.98,.995):
                required=(.95/(1-common))**(1/people)
                yield {"independent_people_given_site_condition":people,"common_mode_unavailability":common,
                       "individual_availability_given_no_shared_outage":individual,
                       "joint_with_common_mode":round((1-common)*individual**people,8),
                       "individual_availability_required_for_ninety_five":round(required,8) if required<=1 else "",
                       "possible_at_this_common_mode":required<=1}


def qualification_precision():
    for n in (10,30,59,100):
        yield {"emergency_originals_all_passed":n,"independent_one_sided_95_success_lower_for_no_failures":round(.05**(1/n),8)}


def anchor_program_budget():
    """Real resource cost of operating the depicted bounded anchor analogue."""
    for label,hours,extra_roles,prep in (
        ("daytime_independent_rotas",4160,1,9600000),
        ("continuous_independent_rotas",8760,1,12900000),
        ("continuous_extra_specialist",8760,2,14300000),
    ):
        staff=ceil(hours/1720)*(1+extra_roles)
        joint_ring=staff*155000
        terminal_contracts=6*145000
        essential_audit=462000
        recurrent=joint_ring+terminal_contracts+essential_audit
        npv_cost=prep
        for n in range(1,11):
            forecast=round(recurrent*(1.022**(n-1)))
            npv_cost+=forecast/(1+P["discount_rate"])**n
            yield {"funded_case":label,"program_year":n,"distinct_independently_staffed_role_rotas":1+extra_roles,
                   "planned_coverage_hours_per_role_per_year":hours,"productive_hours_per_fte":1720,
                   "paid_fte_for_role_cover":staff,"separate_site_authorities":6,"initial_preparation":prep if n==1 else 0,
                   "year_one_staff_payroll_and_cover":joint_ring,"year_one_separate_site_contracts":terminal_contracts,
                   "year_one_recurring_independent_assurance":essential_audit,"annual_cash_funding_required":forecast,
                   "cumulative_discounted_real_resource_cost":round(npv_cost)}



def admissions(offer,case,opening,demand):
    h=offer.get("hardware")
    stock=[0,0]
    for year,(us,export) in enumerate(zip(*demand),opening):
        ready=year>=case["robotics_available"]
        old=sum(stock)
        retained=[round(s*(1-case["churn"])) for s in stock]
        parts=warranty=0
        cap=us+export
        if h:
            starts=h["qualified_starts_per_year"] if ready else h["conventional_starts_per_year"]
            parts=floor(starts*case["wearable_yield"])
            warranty=ceil(h["fallback_reserve_per_active_account"]*old)
            issue=h["qualified_new_issue_capacity"] if ready else h["conventional_new_issue_capacity"]
            cap=min(max(0,parts-warranty),issue)
        usa=min(us,cap,offer["us_sam"]-retained[0])
        global_other=min(export,cap-usa,offer["export_sam"]-retained[1])
        stock=[retained[0]+usa,retained[1]+global_other]
        yield {"year":year,"physical_automation_ready":ready,"u_s_requested":us,"export_requested":export,
               "u_s_admitted":usa,"export_admitted":global_other,"wearable_qualified_package_output":parts if h else "",
               "wearable_warranty_and_reissue_reserve":warranty if h else "",
               "max_independently_validated_new_wearable_issues":cap if h else "",
               "new_wearable_issues":usa+global_other if h else 0,
               "wearable_reissue_capacity_shortfall":max(0,warranty-parts) if h else 0}


def finance(offer,case,opening,capacity):
    term={**P,"first_year":opening}
    us=[r["u_s_admitted"] for r in capacity]
    exports=[r["export_admitted"] for r in capacity]
    h=offer.get("hardware")
    previous_package_working_capital=0.
    cumulative=npv=-(offer["initial_investment"]*case["cost_multiplier"])
    peak=-cumulative
    for r,c in zip(simulate(term,offer,case,us,exports),capacity):
        new=r["new_us_accounts"]+r["new_non_us_accounts"]
        if h and c["wearable_reissue_capacity_shortfall"]:
            raise ValueError("Existing wearable reserve exceeds qualified production.")
        retail=fixture_cost=0.
        ready=c["physical_automation_ready"]
        if h:
            unit_cost=h["parts"]/case["wearable_yield"]+(h["qualified_handling"] if ready else h["ordinary_handling"])
            fixture_cost=(new+c["wearable_warranty_and_reissue_reserve"])*unit_cost*case["cost_multiplier"]
            billable=r["new_us_accounts"]+offer["export_price_fraction"]*r["new_non_us_accounts"]
            retail=billable*h["kit_price"]*case["price_multiplier"]
        conventional_cost=new*offer["physical_intake_cost"]*case["cost_multiplier"] if not ready else 0.
        dwc=P["working_capital_fraction_of_revenue"]*retail
        net=r["cash_flow_before_tax_debt"]+retail-fixture_cost-conventional_cost-(dwc-previous_package_working_capital)
        previous_package_working_capital=dwc
        cumulative+=net
        npv+=net/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-cumulative)
        yield {**r,"device_issuance_revenue":round(retail),"wearable_device_and_reissue_cost":round(fixture_cost),
               "conventional_physical_intake_cost":round(conventional_cost),"cash_flow_before_tax_debt":round(net),
               "ending_working_capital":r["ending_working_capital"]+round(dwc),
               "cumulative_cash_including_year_zero":round(cumulative),"peak_cash_deficit":round(peak),
               "npv_including_year_zero":round(npv)}


def wearable_price_boundary(cash):
    offer=P["offers"]["skin_worn_presence_authenticator"]
    for label in ("central","series_high","physical_automation_delayed"):
        fee=offer["annual_us_fee"]*P["cases"][label]["price_multiplier"]
        rows=[r for r in cash if r["offer"]=="skin_worn_presence_authenticator" and r["case"]==label]
        prior=present_value=0.
        for r in rows:
            equivalent=(r["revenue_us"]+r["revenue_non_us"])/fee
            flow_sensitivity=equivalent-P["working_capital_fraction_of_revenue"]*(equivalent-prior)
            present_value+=flow_sensitivity/(1+P["discount_rate"])**r["operating_year"]
            prior=equivalent
        extra=ceil(max(0,-rows[-1]["npv_including_year_zero"])/present_value)
        yield {"case":label,"modeled_us_annual_fee":round(fee,2),"increment_for_fixed_demand_break_even":extra,
               "fixed_demand_zero_npv_annual_fee_approximately":round(fee+extra,2)}


def body_pooling(evidence):
    for case in ("independently_proved_wear","motion_group_error_hidden_when_pooled","withdrawn_or_missing_independent_assessments"):
        rows=[r for r in evidence["body_binding_strata"] if r["case"]==case]
        observations=sum(r["original_independent_nonmatch_assignments"] for r in rows)
        failures=sum(r["observed_false_match"]+r["unresolved_charged_to_false_match"] for r in rows)
        upper=exact_upper(failures,observations)
        yield {"case":case,"total_nonmatch_observations":observations,"pooled_false_matches_and_unresolved":failures,
               "pooled_false_match_upper":round(upper,8),"unsafe_to_conclude_strata_pass_from_pooled_result":
               upper<=.001 and not all(r["stratum_passes_design_targets"] for r in rows)}


def commercial():
    annual,summaries,markets,physical=[],[],[],[]
    for name,o in P["offers"].items():
        market_keys=("buyer_unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        markets.append({"offer":name,**{k:o[k] for k in market_keys},"annual_us_tam_at_list":o["us_tam"]*o["annual_us_fee"],
                        "wearable_kit_list_if_applicable":o.get("hardware",{}).get("kit_price","")})
        for label,c in P["cases"].items():
            opening=o["first_year"]+c["launch_delay"]
            benchmark=TARGET-opening+1
            high=o["high_target"] if label=="series_high" else None
            demand=plan_account_sales(o,c,benchmark,active_target=high)
            capacity=list(admissions(o,c,opening,demand))
            by_year=list(finance(o,c,opening,capacity))
            terms={"offer":name,"case":label}
            physical.extend({**terms,**r} for r in capacity)
            annual.extend({**terms,**r} for r in by_year)
            r,last=by_year[benchmark-1],by_year[-1]
            revenue=sum(r[k] for k in ("revenue_us","revenue_non_us","device_issuance_revenue"))
            costs=sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","wearable_device_and_reissue_cost","conventional_physical_intake_cost"))
            summaries.append({**terms,"first_conditional_year":opening,"u_s_paid_2036":r["us_active_end"],"export_paid_2036":r["non_us_active_end"],
                              "2036_global_receipts":revenue,"2036_global_cash_and_capital_cost":costs,"2036_global_cash":r["cash_flow_before_tax_debt"],
                              "initial_preparation_capital":round(o["initial_investment"]*c["cost_multiplier"]),
                              "peak_financing":last["peak_cash_deficit"],"ten_year_npv":last["npv_including_year_zero"],
                              "series_high_standalone_account_target":high or "",
                              "series_high_account_target_shortfall":max(0,high-r["us_active_end"]) if high else ""})
    return {"annual_cash":annual,"cash_summary":summaries,"paid_market_terms":markets,"physical_capacity":physical}


def study_budget():
    for phase,item,count,cost in (
        ("field","six primary and three replication authority sites with independent counsel",9,215000),
        ("field","scheduled ordinary decisions, negative and emergency field and protected evidence",510,855),
        ("field","authorized endpoint, occupancy and safety evidence",3,294000),
        ("field","real cross-domain eligible durable transfers and independent follow-through",15,26300),
        ("wear","independently recruited and adjudicated nonmatch observations",19500,129),
        ("wear","independently evaluated genuine normal and varied wear observations",3600,177),
        ("wear","consumer protection, accessibility and separate approved pilot review",3,241000),
        ("both","privacy, portability, no-penalty enrollment and publication",1,985000),
    ):
        yield {"phase":phase,"priced_evidence_activity":item,"units":count,"real_2026_unit_price":cost,"budget":count*cost}


def joint_gates(site,evidence):
    ordinary={r["case"]:r["ordinary_field_passes"] for r in site["ordinary_scope_replay"]}
    for scenario,live,recovery,wear,transfer in (
        ("strict_all_qualifying","authorized_recurring","lawful_scoped_recovery","independently_proved_wear","durable_lawful_transfer"),
        ("basic_qualified_presence_wear_limited","authorized_recurring","lawful_scoped_recovery","motion_group_error_hidden_when_pooled","durable_lawful_transfer"),
        ("ordinary_terminal_observation_missing","terminal_ack_only","lawful_scoped_recovery","independently_proved_wear","durable_lawful_transfer"),
        ("emergency_independence_failed","authorized_recurring","same_person_two_roles","independently_proved_wear","durable_lawful_transfer"),
        ("separate_succession_program","authorized_recurring","lawful_scoped_recovery","independently_proved_wear","different_program_same_vendor"),
        ("old_holder_keeps_authority","authorized_recurring","lawful_scoped_recovery","independently_proved_wear","authority_lingers"),
    ):
        recover=all(r["passes_domain_emergency_gate"] for r in evidence["emergency_domain_results"] if r["case"]==recovery)
        worn=all(r["stratum_passes_design_targets"] for r in evidence["body_binding_strata"] if r["case"]==wear)
        successor=next(r["passes_durable_transfer_gate"] for r in evidence["transfer_results"] if r["case"]==transfer)
        main=ordinary[live] and recover
        yield {"case":scenario,"ordinary_gate":ordinary[live],"all_domains_emergency_gate":recover,
               "all_supported_wear_strata_gate":worn,"same_program_transfer_gate":successor,
               "broad_scoped_body_present_qualification":main,"strict_wearable_and_durable_successor":main and worn and successor}


def main():
    ordinary=fixtures()
    extra=assurance()
    plans=list(planning())
    financial=commercial()
    tables={**ordinary,**extra,**financial,"joint_qualification":list(joint_gates(ordinary,extra)),"source_forecast":list(forecast()),
            "wearable_price_boundary":list(wearable_price_boundary(financial["annual_cash"])),"body_pooling_sensitivity":list(body_pooling(extra)),
            "adoption":plans,"series_high_program_backcast":list(modeled_backcast(plans)),
            "approval_availability":list(reliability()),"qualification_precision":list(qualification_precision()),
            "anchor_program_funding":list(anchor_program_budget()),"study_budget":list(study_budget())}
    for name,rows in tables.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
