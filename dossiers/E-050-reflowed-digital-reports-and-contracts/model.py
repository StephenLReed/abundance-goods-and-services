"""Reproduce adoption, weighted evidence and ten-year operating cases."""

from json import loads
from math import ceil
from pathlib import Path
from statistics import NormalDist
import sys

from reach import CLASSES, replay
from records import main as record_replay


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=loads((HERE/"assumptions.json").read_text())
TARGET=P["target_year"]
PLANS={
    "base":((.86,.54,.72),(.89,.46,.64),(.035,.025)),
    "central":((.95,.71,.82),(.97,.62,.75),(.078,.057)),
    "series_high":((.989,.951,.969),(.986,.92,.949),(.213,.17)),
}


def forecast():
    for scenario,broad,report,contract,projection,fixed_given_remaining in (
        ("restricted",.94,.43,.34,.35,.95),("central",.984,.68,.53,.58,.978),("rapid",.997,.89,.79,.81,.995),
    ):
        strict=broad*report*contract
        fixed=(1-strict)*fixed_given_remaining
        yield {"case":scenario,"broad_digital_both_probability":broad,"report_conditional":report,
               "contract_conditional":contract,"strict_both_probability":round(strict,8),
               "projected_conditional":projection,"joint_with_projection":round(strict*projection,8),
               "fixed_conditional_if_strict_event_absent":fixed_given_remaining,"ordered_fixed_path":round(fixed,8),"exact_ratio_within_ordered_choices":round(strict/(strict+fixed),8)}


def frame():
    for sector,(reviewers,report_rate,contract_rate) in P["frame"].items():
        for kind,rate in zip(CLASSES,(report_rate,contract_rate)):
            yield {"sector":sector,"class":kind,"assumed_2036_potential_professional_reviewers":reviewers,
                   "assumed_quarterly_original_episode_rate_including_zeros":rate,
                   "modeled_original_episodes_in_quarter":reviewers*rate}


def adoption(items):
    total={k:sum(r["modeled_original_episodes_in_quarter"] for r in items if r["class"]==k) for k in CLASSES}
    for case,(report,contract,projection) in PLANS.items():
        for kind,(digital,canonical_access,qualified_use),projected_fraction in zip(CLASSES,(report,contract),projection):
            native=digital*canonical_access*qualified_use
            n=total[kind]
            yield {"case":case,"class":kind,"original_episode_denominator":n,"broad_digital_rate":digital,
                   "native_available_and_allowed_given_digital":canonical_access,"qualifying_review_given_available":qualified_use,
                   "native_rate":round(native,9),"native_episodes":round(native*n),
                   "verified_projection_given_native":projected_fraction,"verified_projected_native_episodes":round(n*native*projected_fraction),
                   "minimum_native_episode_count_before_confidence_bound":ceil(n*.5),
                   "minimum_projected_count_at_case_native_point_before_confidence_bound":ceil(n*native*.1)}


def operating_cases():
    summaries,annual,terms=[],[],[]
    for name,o in P["offers"].items():
        terms.append({"offer":name,"unit":o["unit"],"u_s_tam":o["us_tam"],"u_s_sam":o["us_sam"],"export_sam":o["export_sam"],
                      "u_s_recurring_fee":o["annual_us_fee"],"u_s_annual_list_addressable":o["us_tam"]*o["annual_us_fee"],
                      "variable_cost_per_active_year":o["annual_account_cost"],"acquisition_and_onboarding_cost":o["acquisition_and_onboarding_cost"]})
        for case,c in P["case"].items():
            opening=o["first_year"]+c["delay"]
            term={**P,"first_year":opening}
            horizon=TARGET-opening+1
            high=o["high_target"] if case=="series_high" else None
            planned,_=plan_account_sales(o,c,horizon,active_target=high)
            us=[round(n*(1-o["manual_demand_loss"] if case=="physical_automation_late" and 2033<=opening+i<2041 else 1))
                for i,n in enumerate(planned)]
            exports=[round(n*o["export_new_fraction_of_us"]) if i>=o["export_open_year"] else 0 for i,n in enumerate(us,1)]
            modeled=list(simulate(term,o,c,us,exports))
            manual_npv=manual_total=0.
            adjusted_peak=0.
            for row in modeled:
                extra=round(c["cost_multiplier"]*o["manual_extra_new"]*(row["new_us_accounts"]+row["new_non_us_accounts"])) if row["calendar_year"]<c["physical_ready"] else 0
                manual_total+=extra
                manual_npv+=extra/(1+P["discount_rate"])**row["operating_year"]
                adjusted_peak=max(adjusted_peak,row["peak_cash_deficit"],manual_total-row["cumulative_cash_including_year_zero"])
                row["manual_incremental_cost"]=extra
                row["cash_flow_before_tax_debt"]-=extra
                row["cumulative_cash_including_year_zero"]-=round(manual_total)
                row["peak_cash_deficit"]=round(adjusted_peak)
                row["npv_including_year_zero"]-=round(manual_npv)
                row["physical_readiness_in_case"]=row["calendar_year"]>=c["physical_ready"]
                annual.append({"offer":name,"case":case,**row})
            y=modeled[horizon-1]
            revenues=y["revenue_us"]+y["revenue_non_us"]
            costs=sum(y[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","manual_incremental_cost"))
            summaries.append({"offer":name,"case":case,"commercial_opening":opening,"u_s_active_2036":y["us_active_end"],
                              "export_active_2036":y["non_us_active_end"],"global_2036_receipts":revenues,
                              "global_2036_cash_and_capital_costs":costs,"global_2036_net_cash":y["cash_flow_before_tax_debt"],
                              "peak_financing":modeled[-1]["peak_cash_deficit"],"ten_year_npv":modeled[-1]["npv_including_year_zero"],
                              "chosen_high_2036_u_s_accounts":high if high is not None else ""})
    return {"annual_cash":annual,"economics_summary":summaries,"market_terms":terms}


def backcast(reach):
    fractions={
        "report":(.25,.46,.72,1.),"contract":(.20,.41,.65,1.),
        "report_projected":(.09,.25,.55,1.),"contract_projected":(.06,.19,.45,1.),
    }
    for row in reach:
        if row["case"]!="series_high":
            continue
        for endpoint,key in ((row["class"],"native_episodes"),(row["class"]+"_projected","verified_projected_native_episodes")):
            for year,share in zip((2030,2032,2034,2036),fractions[endpoint]):
                yield {"episode_type":endpoint,"year":year,"target_original_q4_episodes":round(row[key]*share),
                       "fraction_of_2036_high_goal":share}


def coverage(adoption_rows,economics):
    providers={r["offer"]:r["u_s_active_2036"] for r in economics if r["case"]=="series_high"}
    for row in adoption_rows:
        if row["case"]!="series_high":
            continue
        kind=row["class"]
        for path,n in (("native",row["native_episodes"]),("projected",row["verified_projected_native_episodes"])):
            counts=[]
            for name,accounts in providers.items():
                projected_provider=name=="authorized_projection_connector"
                if (path=="projected" and not projected_provider) or (path=="native" and projected_provider):
                    continue
                frequency,qualifying=P["high_coverage"][name][kind]
                counts.append(accounts*frequency*qualifying)
            largest=max(counts)
            for overlap in (0,.20,.40):
                distinct=round(largest+(sum(counts)-largest)*(1-overlap))
                yield {"class":kind,"path":path,"modeled_overlap_with_dominant_offer":overlap,"target_original_episodes":n,
                       "qualified_quarterly_episodes_from_modeled_offers":distinct,
                       "other_operator_episodes_required":max(0,n-distinct)}


def partner_capacity(capacity):
    per_partner=250000
    for row in capacity:
        if row["modeled_overlap_with_dominant_offer"]==.2:
            yield {"class":row["class"],"path":row["path"],
                   "model_external_integrations_if_uniform":ceil(row["other_operator_episodes_required"]/per_partner),
                   "assumed_qualified_q4_episodes_per_integration":per_partner,
                   "quarterly_external_episodes":row["other_operator_episodes_required"]}


def projection_capacity(items):
    high=sum(r["verified_projected_native_episodes"] for r in items if r["case"]=="series_high")
    for working_days,sessions,people in ((60,1.5,2),(65,2.4,4),(67,4,6)):
        episodes_per_site=working_days*sessions*people
        yield {"original_projected_episodes_both_classes":high,"working_days":working_days,
               "additional_original_reviews_per_site_day":sessions,"original_qualified_readers_per_review":people,
               "qualified_episodes_per_site_quarter":episodes_per_site,
               "minimum_distinct_room_equivalents_at_given_utilization":ceil(high/episodes_per_site)}


def sample_plan():
    for threshold,points in ((.5,(.51,.52,.55,.62)),(.10,(.11,.12,.15,.21))):
        for observed in points:
            for deff in (1.6,2.2,3.2):
                z=NormalDist().inv_cdf(.95)
                n=ceil(z*z*observed*(1-observed)*deff/(observed-threshold)**2)
                yield {"threshold":threshold,"observed":observed,"design_effect":deff,
                       "required_usable_episodes_in_class_before_refusals":n,
                       "original_target_at_75_percent_evidence_availability":ceil(n/.75)}


def study():
    for phase,item,units,price in (
        ("field","paired workflows and accessible rendering across original organizations",60,6200),
        ("field","classified dual observation on reference, action and time",3600,165),
        ("field","independent archive reproduction and issuer validation exercises",300,960),
        ("field","accessibility, scoped projection and legal retention methods",3,245000),
        ("national","original sampled teams and sector nonresponse contact",5600,385),
        ("national","screen original substantive reader-document-version episodes",48500,72),
        ("national","independent audit including originally unreached episodes",22000,124),
        ("national","cluster weights, redaction, independent reporting and late documentation",1,1120000),
    ):
        yield {"phase":phase,"item":item,"planned_units":units,"real_2026_unit_cost":price,"budget":units*price}


def main():
    record_replay()
    frames=list(frame())
    adoption_rows=list(adoption(frames))
    financial=operating_cases()
    commercial_coverage=list(coverage(adoption_rows,financial["economics_summary"]))
    datasets={**replay(),**financial,"source_forecast":list(forecast()),"professional_frame":frames,
              "adoption":adoption_rows,"high_backcast":list(backcast(adoption_rows)),"high_external_supply":commercial_coverage,
              "integration_capacity":list(partner_capacity(commercial_coverage)),
              "projection_room_capacity":list(projection_capacity(adoption_rows)),"independent_study_budget":list(study()),
              "sampling_sensitivity":list(sample_plan())}
    for name,rows in datasets.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
