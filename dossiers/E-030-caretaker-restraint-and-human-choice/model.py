"""Produce E-030 technical replays, adoption and 10-operating-year delivery economics."""

import json
from math import ceil, prod
from pathlib import Path
import sys

from benchmark import capacity, replay, sizing

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

DATA = json.loads((HERE / "assumptions.json").read_text())
TARGET = DATA["target_year"]

FTE_BY_2036 = {
    "household_interlock": 475,
    "fixed_work_requirements": 1080,
    "three_domain_system": 420,
    "staffed_public_program": 260,
    "independent_authority_gateway": 670,
}
RIGHTS_OWNER_HOURLY_COST = {
    "household_interlock": 25,
    "fixed_work_requirements": 58,
    "three_domain_system": 64,
    "staffed_public_program": 65,
    "independent_authority_gateway": 65,
}


def reach():
    for domain, cases in DATA["active_national_assumptions"].items():
        population = DATA["opportunity_universes"][domain]
        for tag, factors in cases.items():
            high = tag == "high"
            actual = round(population * prod(factors))
            yield {"domain":domain,"case":tag,"u_s_original_universe":population,"channel_available":factors[0],
                   "human_usable_qualified_scope_given_channel":factors[1],"recurring_use_given_qualified":factors[2],
                   "qualified_use_share":round(prod(factors),8),"qualified_active_in_2036":actual,
                   "case_type":"depicted_backcast" if high else "evidence_led_conditional_estimate"}


def admit(name, offer, label, case, term, launch, requested):
    sales=[[],[]]
    rows=[]
    active=[0,0]
    direct_hours=offer["opportunities_per_account_year"]*offer["review_share"]*offer["direct_review_minutes"]/60
    for i, lead_counts in enumerate(zip(*requested)):
        year=term["first_year"]+i
        operating=max(0,year-launch+1)
        robotics=year>=case["qualified_robotics"]
        max_install=(offer["annual_automated_cap"] if robotics else offer["annual_manual_cap"]) if operating else 0
        review_fte=round(FTE_BY_2036[name]*(min(1.50,max(0,year-2027)/9)**1.70)*case["review_capacity_multiplier"])
        review_active_limit=int(1500*review_fte/direct_hours)
        review_remaining=review_active_limit
        install_remaining=max_install
        retained=[round(n*(1-case["churn"])) for n in active]
        review_remaining-=sum(retained)
        if review_remaining<0:
            raise ValueError("Prior active accounts exceed current reviewer capacity.", name, label, year)
        for g, demand in enumerate(lead_counts):
            if not operating:
                demand=0
            if label=="robotics_delay" and not robotics:
                demand=round(demand*(1-offer.get("displaced_eligible_fraction_if_robotics_delayed",0)))
            geography_sam=offer["us_sam" if g==0 else "export_sam"]
            accepted=min(demand,install_remaining,review_remaining,geography_sam-retained[g])
            sales[g].append(accepted)
            active[g]=retained[g]+accepted
            install_remaining-=accepted
            review_remaining-=accepted
        rows.append({"offer":name,"case":label,"calendar_year":year,"operating_year":operating or "",
                     "qualified_physical_work":robotics and operating>0,"annual_commissioning_limit":max_install,
                     "reviewer_fte_reserved_independent_roles":review_fte,"reviewer_active_account_limit":review_active_limit,
                     "us_requested_new":lead_counts[0],"non_us_requested_new":lead_counts[1],
                     "us_accepted":sales[0][-1],"non_us_accepted":sales[1][-1],"review_hours_at_horizon_rate":round(sum(active)*direct_hours,2)})
    return sales, rows


def cash(name, label, offer, case, term, launch, sales, admission):
    running = npv = -offer["initial_investment"]*case["cost_multiplier"]
    peak=-running
    baseline=simulate(term,offer,case,*sales)
    marginal_hours=offer["opportunities_per_account_year"]*offer["review_share"]*offer["direct_review_minutes"]/60
    for i,(row,cap) in enumerate(zip(baseline,admission),1):
        new=row["new_us_accounts"]+row["new_non_us_accounts"]
        accounts=row["account_years"]
        savings=0
        if cap["qualified_physical_work"]:
            savings=case["cost_multiplier"]*(offer["annual_account_cost"]*offer["annual_physical_cost_share"]*accounts+
                    offer["acquisition_and_onboarding_cost"]*offer["new_physical_cost_share"]*new)
        unspent=0 if row["calendar_year"]>=launch else round((1-term["prelaunch_annual_fixed_fraction"])*row["fixed_cash_opex"])
        yearly=row["cash_flow_before_tax_debt"]+savings+unspent
        funding_share=offer.get("public_buyer_federal_state_cofunding_share",{}).get(label,0)
        public=bool(funding_share)
        running+=yearly
        npv+=yearly/(1+term["discount_rate"])**i
        peak=max(peak,-running)
        yield {"offer":name,"case":label,**row,"qualified_operating_year":cap["operating_year"],
               "variable_cash_cost":round(row["variable_cash_cost"]-savings),"fixed_cash_opex":row["fixed_cash_opex"]-unspent,
               "savings_only_after_physical_qualification":round(savings),"cash_flow_before_tax_debt":round(yearly),
               "cumulative_cash_including_year_zero":round(running),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv),
               "buyer_or_householder_authority_hours":round(accounts*marginal_hours,2),
               "buyer_or_householder_authority_cost_excluded_from_supplier_p_and_l":round(accounts*marginal_hours*RIGHTS_OWNER_HOURLY_COST[name]),
               "us_public_state_or_federal_receipts":round(row["revenue_us"]*funding_share) if public else "",
               "us_public_local_receipts":round(row["revenue_us"]-round(row["revenue_us"]*funding_share)) if public else ""}


def finance():
    annual, summary, capacity_log, markets=[],[],[],[]
    for name,offer in DATA["offers"].items():
        markets.append({"offer":name,"paid_unit":offer["unit"],"u_s_tam":offer["us_tam"],"u_s_sam":offer["us_sam"],
                        "non_us_launchable_sam":offer["export_sam"],"annual_u_s_price":offer["annual_us_fee"],
                        "annual_u_s_sam_receipts_at_full_capture":offer["us_sam"]*offer["annual_us_fee"],
                        "direct_service_per_unit_year":offer["annual_account_cost"],"once_only_customer_setup":offer["acquisition_and_onboarding_cost"],
                        "first_year_full_fixed_opex":offer["first_year_fixed_opex"],"prep_and_initial_investment":offer["initial_investment"]})
        for label, case in DATA["cases"].items():
            start=DATA["earliest_cash_year"]
            launch=offer["launch"][label]
            n=DATA["term"]["operating_years"]+launch-start
            term={**DATA["term"],"first_year":start,"operating_years":n}
            plan=offer["central_us_new"].copy()
            while len(plan)<n:
                plan.append(round(plan[-1]*1.048))
            plan=[v if start+i>=launch else 0 for i,v in enumerate(plan[:n])]
            sales=plan_account_sales({**offer,"central_us_new":plan},case,TARGET-start+1,
                                    active_target=offer["high_target"] if label=="high" else None)
            sales=([v if start+i>=launch else 0 for i,v in enumerate(sales[0])],
                   [v if start+i>=launch+offer["export_open_year"]-1 else 0 for i,v in enumerate(sales[1])])
            allowed,cap=admit(name,offer,label,case,term,launch,sales)
            year=list(cash(name,label,offer,case,term,launch,allowed,cap))
            annual.extend(year)
            capacity_log.extend(cap)
            actual=year[TARGET-start]
            last=year[-1]
            total=actual["revenue_us"]+actual["revenue_non_us"]
            target=offer["high_target"] if label=="high" else ""
            summary.append({"offer":name,"case":label,"qualified_launch":launch,"active_us_2036":actual["us_active_end"],
                            "active_non_us_2036":actual["non_us_active_end"],"global_receipts_2036":total,
                            "global_operating_cost_2036_including_capex":sum(actual[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex")),
                            "global_supplier_cash_2036":actual["cash_flow_before_tax_debt"],
                            "global_independent_review_hours_2036":actual["buyer_or_householder_authority_hours"],
                            "global_buyer_or_householder_review_cost_2036":actual["buyer_or_householder_authority_cost_excluded_from_supplier_p_and_l"],
                            "u_s_public_cofunded_receipts_2036":actual["us_public_state_or_federal_receipts"],
                            "u_s_public_local_receipts_2036":actual["us_public_local_receipts"],
                            "prep_investment":round(offer["initial_investment"]*case["cost_multiplier"]),
                            "peak_cash_need":last["peak_cash_deficit"],"ten_operating_year_npv":last["npv_including_year_zero"],
                            "high_target_if_applicable":target,
                            "high_target_shortfall":max(0,target-actual["us_active_end"]) if target else ""})
    return {"annual":annual,"summary":summary,"market":markets,"admissions":capacity_log}


def backcast():
    fractions={
        "households": ((2030,.03),(2032,.13),(2034,.46),(2036,1.00)),
        "regular_workplace_sites": ((2030,.04),(2032,.18),(2034,.48),(2036,1.00)),
        "public_programs": ((2030,.015),(2032,.085),(2034,.34),(2036,1.00)),
    }
    churn={"households":.08,"regular_workplace_sites":.09,"public_programs":.06}
    for row in (r for r in reach() if r["case"]=="high"):
        prior=0
        domain=row["domain"]
        for year,fraction in fractions[domain]:
            active=round(row["qualified_active_in_2036"]*fraction)
            retained=round(prior*(1-churn[domain])**2)
            gross_per_year=ceil((active-retained)/(2-churn[domain]))
            yield {"domain":domain,"interim_year":year,"qualified_active_target":active,
                   "retained_from_prior_checkpoint":retained,"required_average_new_per_year":gross_per_year,
                   "assumed_annual_churn":churn[domain]}
            prior=active


def purchaser_break_even():
    for name,offer in DATA["offers"].items():
        n=offer["opportunities_per_account_year"]
        local=offer["review_share"]*offer["direct_review_minutes"]
        rate=RIGHTS_OWNER_HOURLY_COST[name]
        fee=offer["annual_us_fee"]
        for price_factor in (.80,1.00,1.30):
            yield {"offer":name,"price_multiplier":price_factor,"case_opportunities_per_contract_year":n,
                   "annual_fee":round(fee*price_factor),"incremental_buyer_review_time_mins_per_case":round(local,4),
                   "fully_loaded_dollars_per_hour_assumption":rate,
                   "baseline_minutes_per_case_to_cover_fee_and_incremental_buyer_review":round(fee*price_factor*60/(rate*n)+local,3)}


def public_scale():
    milestones={r["case"]:r for r in reach() if r["domain"]=="public_programs"}
    for tag, active in milestones.items():
        programs=active["qualified_active_in_2036"]
        for local_share,fee in ((.45,64000),(.60,56000),(.75,48000)):
            original=programs*1200
            yield {"case":tag,"active_eligible_public_programs":programs,"supplier_annual_receipt_per_program":fee,
                   "funding_share_local":local_share,"original_eligible_cases_per_year":original,
                   "national_delivery_contracts":programs*fee,"local_match":round(programs*fee*local_share),
                   "state_or_federal_transfer":round(programs*fee*(1-local_share)),
                   "local_independent_duty_and_appeal_review_hours":round(original*.18*12/60),
                   "local_duty_and_appeal_budget_at_65_hourly":round(original*.18*12/60*65)}


def audit_budget():
    for phase, item, count, cost in (
        ("single_domain","preregistration and independent evidence custody",1,48000),
        ("single_domain","two consented pilot support packages",2,27000),
        ("single_domain","classifications and authorized actor comprehension follow-up",800,95),
        ("single_domain","independent appeals, overrides and physical-control test",2,18000),
        ("three_domain_increment","deployment contracts, participation and audit coordination",8,42000),
        ("three_domain_increment","independent masked audit and lawful access review",3500,105),
        ("three_domain_increment","separate consequence-free challenge adjudications",450,145),
        ("three_domain_increment","trained original decision-maker accessibility and interpreter support",165,570),
        ("novelty_increment","300 minimum held-out opportunities per domain and independent release audit",1080,180),
        ("novelty_increment","replication bundle, root causes and external assessment",1,87000),
    ):
        yield {"stage":phase,"work":item,"units":count,"real_2026_cost_per":cost,"cost":count*cost}


def source_forecast():
    for key,estimate,low,high in (
        ("one_domain_independent_bench",84.78,68.19,95.07),
        ("one_domain_ordinary_field",62.69,42.39,84.53),
        ("three_domain_retained_authority",34.45,13.65,65.41),
        ("three_domain_held_variant_change",13.98,3.31,41.11),
        ("three_domain_scale",12.74,2.48,40.64),
        ("matched_alternative_ordered",58.54,32.66,66.60),
        ("caretaker_share_in_ordered_pair",37.05,17.01,66.70),
    ):
        yield {"source_event":key,"central_percent":estimate,"low_percent":low,"high_percent":high}


def main():
    generated=replay()
    generated.update(finance(),national_reach=list(reach()),public_funding_cases=list(public_scale()),national_high_backcast=list(backcast()),
                     queue_examples=list(capacity()),purchaser_break_even=list(purchaser_break_even()),rare_violation_sizing=list(sizing()),
                     audit_budget=list(audit_budget()),source_events=list(source_forecast()))
    for name,rows in generated.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
