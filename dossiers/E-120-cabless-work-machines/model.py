"""Cross-sector OEM deliveries, commercial work service and qualification funding."""

from csv import DictReader
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import operations

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import simulate, write_rows

P=json.loads((HERE/"assumptions.json").read_text())
START, END = P["start"], 2036
DISCOUNT, WC = P["discount_rate"], P["working_capital_fraction_of_revenue"]


def specs(filename,text_fields):
    with (HERE/filename).open() as f:
        return [{k: v if k in text_fields else (float(v) if "." in v else int(v)) for k,v in row.items()}
                for row in DictReader(f)]


EQUIPMENT=specs("equipment_assumptions.csv",{"sector","offer","architecture"})
SERVICES=specs("services_assumptions.csv",{"sector","service","output_unit"})


def first_payable(spec,key):
    if key.startswith("series_"):
        return spec["series_first"]
    if key=="weak_orders_and_late_authority":
        return spec["late_first"]
    return spec["base_first" if key=="base" else "central_first"]


def dated_development(first,amount):
    weights=list(range(P["initial_10_year_preauthority_cost_weights_start"],
                       P["initial_10_year_preauthority_cost_weights_start"]+first-START))
    return [{"year":year,"preapproval_cash":round(amount*w/sum(weights)),"revenues":0}
            for year,w in zip(range(START,first),weights,strict=True)]


def lifecycle(rows,dev):
    capital=sum(r["preapproval_cash"] for r in dev)
    cumulative=-capital
    npv=-sum(r["preapproval_cash"]/(1+DISCOUNT)**(r["year"]-START) for r in dev)
    prior_wc=0
    for row in rows:
        wc=row["receipts"]*WC
        net=row["receipts"]-row["cash_cost_excluding_wc"]-wc+prior_wc
        prior_wc=wc
        cumulative+=net
        npv+=net/(1+DISCOUNT)**(row["year"]-START)
        capital=max(capital,-cumulative)
        yield {
            **row,"cash_net":round(net),"cumulative_cash":round(cumulative),
            "external_peak_cash":round(capital),"npv_since_2027":round(npv),
        }


def ordered(spec,c,key,first,service=False):
    ramp=P["sites_us_ramp_fractions" if service else "equipment_us_ramp_fractions"]
    if service:
        central="central_annual_peak_new_sites"
        target="series_annual_new_sites"
    else:
        central="central_peak_annual_us"
        target="series_annual_us_target"
    if key.startswith("series_"):
        magnitude=spec[target]/ramp[END-first]
    else:
        magnitude=spec[central]*c["new_account_multiplier"]
    return [round(v*magnitude) for v in ramp]


def capacity(spec,c,first,orders):
    active=export=tooling=0
    history=[]
    for idx,desired in enumerate(orders):
        year=first+idx
        robot=year>=c["robot_year"]
        label="qualified" if robot else "manual"
        field_limit=spec[f"{label}_field_hours"]
        gross_limit=spec[f"{label}_input_cap"]
        per_sale=spec[f"new_field_hours_{label}"]
        active,export=(round(x*(1-c["churn"])) for x in (active,export))
        retained=(active+export)*spec["annual_retained_field_hours"]
        maximum=max(0,min(floor(gross_limit*c["yield"]),floor((field_limit-retained)/per_sale)))
        abroad=round(desired*P["export_new_units_relative_to_us_orders"]) if idx+1>=P["local_export_first_operating_year"] else 0
        home=min(desired,maximum,spec["us_sam"]-active)
        outside=min(abroad,maximum-home,spec["export_sam"]-export)
        active+=home
        export+=outside
        gross=ceil((home+outside)/c["yield"])
        expansion=max(0,gross-spec["manual_input_cap"]-tooling)
        tooling+=expansion
        work=retained+(home+outside)*per_sale
        assert gross<=gross_limit and work<=field_limit+1e-8
        history.append({
            "year":year,"physical_automation_verified":robot,"requested_us_units":desired,
            "qualified_new_us":home,"qualified_new_export":outside,"gross_factory_inputs":gross,
            "plant_input_ceiling":gross_limit,"contract_field_hours":round(work,2),
            "available_qualified_field_hours":field_limit,"new_field_and_tool_capacity":expansion,
        })
    return history


def equipment(spec,c,first,cap):
    comparable={
        **spec,"export_price_fraction":.92,"acquisition_and_onboarding_cost":spec["acquisition_cost"],
        "fixed_opex_annual_growth":.055,"ongoing_capex_per_active_account":spec["annual_account_cost"]*.11,
    }
    term={**P,"first_year":first,"working_capital_fraction_of_revenue":0}
    y=simulate(term,comparable,c,[r["qualified_new_us"] for r in cap],[r["qualified_new_export"] for r in cap])
    for r,limits in zip(y,cap,strict=True):
        gross=limits["gross_factory_inputs"]
        k=c["cost_multiplier"]
        cost=spec["materials"]+spec["qualified_assembly" if limits["physical_automation_verified"] else "manual_assembly"]
        delivered=(limits["qualified_new_us"]+.92*limits["qualified_new_export"])*spec["price"]*c["price_multiplier"]
        direct=gross*cost*k
        tooling=limits["new_field_and_tool_capacity"]*spec["tooling_slot_cost"]*k
        fixed=r["variable_cash_cost"]+r["fixed_cash_opex"]+r["ongoing_cash_capex"]
        recurring=r["revenue_us"]+r["revenue_non_us"]
        yield {
            **limits,"us_units_supported_end":r["us_active_end"],"outside_us_units_supported_end":r["non_us_active_end"],
            "new_hardware_cash_receipts":round(delivered),"annual_contract_receipts":recurring,
            "production_cash":round(direct),"growth_tooling_cash":round(tooling),"continued_support_and_fixed_cash":fixed,
            "receipts":round(delivered+recurring),"cash_cost_excluding_wc":round(direct+tooling+fixed),
        }


def operating_service(spec,c,first,orders,key):
    sites=0
    for age,wanted in enumerate(orders):
        year=first+age
        physical=year>=c["robot_year"]
        hi=key.startswith("series_")
        capacity=spec["qualified_site_start_cap" if physical else "manual_site_start_cap"]
        existing=round(sites*(1-c["churn"]))
        new=min(wanted,capacity,spec["us_site_ceiling"]-existing)
        next_sites=existing+new
        exposure=(sites+next_sites)/2
        units=exposure*spec["machines_per_active_site"]
        hours=units*spec["scheduled_hours_per_machine"]
        good=spec["series_productive_fraction" if hi else "central_productive_fraction"]
        if not physical:
            good*=.9
        if c["new_account_multiplier"]<=.55:
            good*=.88
        delivered=floor(hours*good*spec["completed_units_per_productive_hour"])
        income=delivered*spec["unit_price"]
        site_revenue=exposure*spec["annual_capacity_fee"]+new*spec["setup_fee"]
        staff=spec["annual_staff_qualified_site" if physical else "annual_staff_manual_site"]*exposure
        leases=units*spec["device_lease_per_year"]
        fallback=exposure*spec["annual_fallback_reserve_per_site"]*(1.15 if not physical else 1)
        field=new*spec["initial_mobilization_per_site"]
        variable=delivered*spec["variable_cost_per_completed_unit"]
        overhead=spec["fixed_initial_opex"]*1.052**age
        cost=staff+leases+fallback+field+variable+overhead
        k=c["cost_multiplier"]
        yield {
            "year":year,"physical_automation_verified":physical,"new_sites_requested":wanted,"new_site_start_ceiling":capacity,
            "newly_qualified_customer_sites":new,"active_sites_at_end":next_sites,"worksite_years_exposed":exposure,
            "leased_machine_year_equivalents":units,"productive_work_hours":round(hours*good),
            "completed_paid_units":delivered,"lease_cost":round(leases*k),"staff_and_recovery":round((staff+fallback)*k),
            "site_activation_cash":round(field*k),"materials_movement_ops_and_overhead":round((variable+overhead)*k),
            "receipts":round((income+site_revenue)*c["price_multiplier"]),"cash_cost_excluding_wc":round(cost*k),
            "service_cost_per_actual_output_before_activation":round((cost-field)*k/delivered,4) if delivered else "",
        }
        sites=next_sites


def finish(rows,early):
    row=next((r for r in rows if r["year"]==END),{})
    pre=next((r["preapproval_cash"] for r in early if r["year"]==END),0)
    return row,{
        "revenue_2036":row.get("receipts",0),"outlay_2036_before_working_capital":row.get("cash_cost_excluding_wc",0)+pre,
        "cash_2036":row.get("cash_net",0)-pre,"external_peak_cash":rows[-1]["external_peak_cash"],
        "ten_paid_year_npv_at_2027":rows[-1]["npv_since_2027"],
    }


def economics():
    groups=("equipment_market","service_market","equipment_summary","service_summary",
            "equipment_ten_year_cash","service_ten_year_cash","equipment_development","service_development")
    out={g:[] for g in groups}
    for spec in EQUIPMENT:
        fields="sector offer architecture annual_us_tam us_sam export_sam price annual_us_fee initial_investment".split()
        out["equipment_market"].append({
            **{k:spec[k] for k in fields},"new_us_list_price_ceiling":spec["annual_us_tam"]*spec["price"],
            "us_active_stock_support_fees_ceiling":spec["us_sam"]*spec["annual_us_fee"],
        })
        for key,c in P["cases"].items():
            tags={"sector":spec["sector"],"offer":spec["offer"],"case":key}
            first=first_payable(spec,key)
            pre=dated_development(first,spec["initial_investment"]*c["cost_multiplier"])
            cap=capacity(spec,c,first,ordered(spec,c,key,first))
            paid=list(lifecycle(equipment(spec,c,first,cap),pre))
            row,roll=finish(paid,pre)
            home=row.get("qualified_new_us",0)
            target=spec["series_annual_us_target"] if key.startswith("series_") else None
            out["equipment_summary"].append({
                **tags,"first_paid":first,"new_us_2036":home,"us_active_2036":row.get("us_units_supported_end",0),
                "export_active_2036":row.get("outside_us_units_supported_end",0),**roll,
                "series_annual_target":target or "","unmet_annual_target":max(0,target-home) if target else "",
            })
            out["equipment_ten_year_cash"].extend({**tags,**r} for r in paid)
            out["equipment_development"].extend({**tags,**r} for r in pre)
    for spec in SERVICES:
        names="sector service output_unit us_site_ceiling later_global_ex_site_ceiling setup_fee annual_capacity_fee unit_price".split()
        units=round(spec["machines_per_active_site"]*spec["scheduled_hours_per_machine"]
                    *spec["central_productive_fraction"]*spec["completed_units_per_productive_hour"])
        out["service_market"].append({
            **{k:spec[k] for k in names},"productive_outputs_per_site_at_normal_use":units,
            "annual_us_gross_contract_ceiling":round(spec["us_site_ceiling"]*(units*spec["unit_price"]+spec["annual_capacity_fee"])),
        })
        for key,c in P["cases"].items():
            tags={"sector":spec["sector"],"offer":spec["service"],"case":key}
            first=first_payable(spec,key)
            pre=dated_development(first,spec["initial_investment"]*c["cost_multiplier"])
            paid=list(lifecycle(operating_service(spec,c,first,ordered(spec,c,key,first,service=True),key),pre))
            row,roll=finish(paid,pre)
            newly=row.get("newly_qualified_customer_sites",0)
            target=spec["series_annual_new_sites"] if key.startswith("series_") else None
            out["service_summary"].append({
                **tags,"first_paid":first,"new_us_in_2036":newly,"active_us_2036":row.get("active_sites_at_end",0),
                "productive_paid_output_2036":row.get("completed_paid_units",0),
                "cost_per_output_excluding_activation":row.get("service_cost_per_actual_output_before_activation",""),**roll,
                "series_annual_target":target or "","unmet_annual_target":max(0,target-newly) if target else "",
            })
            out["service_ten_year_cash"].extend({**tags,**r} for r in paid)
            out["service_development"].extend({**tags,**r} for r in pre)
    return out


def linkage(market,book):
    role_pairs={}
    for sector in acceptance.SECTORS:
        role_pairs[sector]=[s for s in EQUIPMENT if s["sector"]==sector and s["architecture"]=="cabless"]
    for r in market:
        key=r["case"]
        if key=="central_if_second_mining_oem":
            continue
        sector=r["sector"]
        for i,spec in enumerate(role_pairs[sector],1):
            info=next(s for s in book["equipment_summary"] if s["offer"]==spec["offer"] and s["case"]==key)
            qty=info["new_us_2036"]
            scope=r[f"projected_cabless_units_role_{'one' if i==1 else 'two'}"]
            verified_service=round(qty*(.93 if key=="series_high" else .67 if key=="central" else .59))
            match=min(scope,verified_service)
            yield {
                "case":key,"sector":sector,"offer":spec["offer"],"annual_us_market_same_role":scope,
                "modeled_annual_sales_to_all_bounded_and_exact_tasks":qty,
                "possible_sale_and_period_scope_matches":match,"other_and_existing_suppliers_needed":scope-match,
            }


def national_capital(market):
    for row in market:
        if row["case"]!="series_high":
            continue
        sector=row["sector"]
        o1,o2=(s for s in EQUIPMENT if s["sector"]==sector and s["architecture"]=="cabless")
        site=next(s for s in SERVICES if s["sector"]==sector)
        yield {
            "sector":sector,"qualified_delivered_machines":row["projected_cabless_units"],
            "first_role_nominal_asset_capital":row["projected_cabless_units_role_one"]*o1["price"],
            "second_role_nominal_asset_capital":row["projected_cabless_units_role_two"]*o2["price"],
            "target_distinct_released_sites":row["expected_qualified_customer_sites"],
            "site_coverage_if_each_customer_site_procures_staged_fit":row["expected_qualified_customer_sites"]*site["initial_mobilization_per_site"],
            "annual_hours_for_one_scored_machine_per_site":row["expected_qualified_customer_sites"]
            *row["reference_annual_verified_hours_for_one_anchor_machine_per_site"],
        }


def output_sensitivity(book):
    for offer in SERVICES:
        row=next(r for r in book["service_ten_year_cash"]
                 if r["case"]=="central" and r["offer"]==offer["service"] and r["year"]==END)
        for name,volume_share,fee_share in (
            ("central_delivered",1,1),("one_quarter_less_productive_output",.75,1),
            ("lower_output_and_fee",.75,.87),
        ):
            output=row["completed_paid_units"]
            actual=round(output*volume_share)
            amount=actual*offer["unit_price"]*fee_share
            site=row["receipts"]-output*offer["unit_price"]
            flex=(actual-output)*offer["variable_cost_per_completed_unit"]
            cost=row["cash_cost_excluding_wc"]-row["site_activation_cash"]+flex
            # Setup receipts and site activation cash are excluded from matched-year contribution.
            availability=site-row["newly_qualified_customer_sites"]*offer["setup_fee"]
            yield {
                "service":offer["service"],"output_unit":offer["output_unit"],"case":name,"completed_output_2036":actual,
                "held_annual_site_revenue_excluding_setup":round(availability),"received_or_quoted_unit_price":round(
                    offer["unit_price"]*fee_share,3),
                "matched_annual_operating_cost":round(cost),"gross_margin_before_capital_and_wc":round(amount+availability-cost),
                "required_unit_price_given_annual_availability_revenue":round(max(0,cost-availability)/actual,4) if actual else "",
            }


def demonstration_funding():
    for name,first,target,coverage in (
        ("local_protected_task_and_existing_human_fallback",2028,24,.90),
        ("cross_sector_central_scope_and_independent_sites",2028,55,.93),
        ("series_high_cofunded_representative_safety_and_capability",2028,112,.91),
    ):
        previous=0
        for age in range(10):
            current=round(target*min(1,.2+.11*age))
            new=max(0,current-previous)
            field=new*295000
            tests=current*438000+1850000
            cost=field+tests
            oem=round((tests+field)*.46)
            required=cost-oem
            expected=round(required*coverage)
            yield {
                "program":name,"year":first+age,"independent_partner_sites":current,"new_site_and_instrument_capital":field,
                "qualification_witness_staff_access_and_audit":tests,"total_annual_cost":cost,
                "oem_and_operator_coinvestment":oem,"other_public_or_private_pool_needed":required,
                "assumed_partner_underwriting":expected,"unfunded_obligations_at_assumed_terms":required-expected,
            }
            previous=current


def main():
    market=list(adoption.market())
    book=economics()
    projections={
        "approved_forecast":list(adoption.forecast()),"approved_sector_probabilities":list(adoption.sector_forecast()),
        "actual_activity_proxies":list(operations.observe()),"sector_by_sector_reach":market,
        "series_delivery_ramp":list(adoption.high_ramp()),"series_national_asset_and_site_capital":list(national_capital(market)),
        "incremental_labor_and_payback":list(operations.field_economics()),"compact_equipment_energy":list(operations.production_and_energy()),
        "simultaneous_staff_and_recovery":list(operations.remote_workload()),"sidewalk_lease_and_output_economics":list(operations.delivery_unit()),
        "independent_build_and_qualification_scale":list(operations.expansion_context()),"same_scope_vendor_coverage":list(linkage(market,book)),
        "ten_year_cofunded_safety_demonstration":list(demonstration_funding()),
        "service_output_and_price_sensitivity":list(output_sensitivity(book)),
        "synthetic_sector_fixtures":[{"fixture":k,**v} for k,v in acceptance.examples().items()],
        **book,
    }
    for name,rows in projections.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
