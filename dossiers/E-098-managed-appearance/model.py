#!/usr/bin/env python3
"""Reproduce same-person appearance participation and its component delivery."""

import json
from math import ceil, floor, log2
from pathlib import Path
import sys

from qualification import individual_scores, person_checks

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def split_count(amount, weights):
    if amount == 0:
        return [0]*len(weights)
    total = sum(weights)
    whole, fractions = zip(*(divmod(amount*w,total) for w in weights))
    parts = list(whole)
    for i in sorted(range(len(weights)),key=lambda i:fractions[i],reverse=True)[:amount-sum(parts)]:
        parts[i] += 1
    return parts


def expected(patterns, field, *, broader_only=False):
    return sum(n for a,b,n in patterns if field in (b if broader_only else a)
               and (not broader_only or field not in a))


def cases(config):
    source = config["participation"]
    base, central, high = (source[key] for key in ("base","central","high"))
    for i,name,parameters in ((0,"base",base),(1,"central",central),(2,"depicted_high",high)):
        yield i,name,parameters
    yield 1,"central_60s_only",{**central,"relaxed":True}
    yield 2,"clinical_effect_missing",{**high,"no_effect":True}
    yield 2,"e079_age_scope_only",{**high,"restricted":True}
    yield 2,"e079_march_2036_launch",{**high,"late_launch":True}
    yield 2,"early_supply_stress",{**high,"timely_clinical_fraction":.90,"capacity":.68}
    yield 2,"delayed_robotics",{**high,"robot_year":2040}
    yield 2,"compact_coverage_stress",{**high,"eligible_compact_fraction":.68}
    yield 2,"price_and_yield_stress",{**high,"price_factor":.84,"tailoring_yield_reduction":.10,"cost_factor":1.14}
    yield 2,"dispersed_modalities",{**high,"dispersed":True}


def member_patterns(case):
    compatible = set(case["relaxed_compatible_patterns"]) if case.get("relaxed") else set()
    for index,(advanced,broader,n) in enumerate(case["patterns"]):
        if index in compatible:
            advanced += "m"
        assert set(advanced)-{"c"} <= set(broader)
        assert ("e" in advanced)==("e" in broader)
        yield advanced,broader,n


def by_age(config, case):
    population = config["population"]
    clinical = config["therapy"]
    occupants = list(population.values())
    patterns = list(member_patterns(case))
    signed_care = clinical["completed"] if expected(patterns,"c") else [0]*len(occupants)
    survivors = {"clinical":signed_care.copy(),
                 "nonclinical":[pop-used for pop,used in zip(occupants,signed_care,strict=True)]}
    for advanced,broader,n in patterns:
        key = "clinical" if "c" in advanced else "nonclinical"
        portions = split_count(n,survivors[key])
        survivors[key] = [n-portion for n,portion in zip(survivors[key],portions,strict=True)]
        for group,count in zip(population,portions,strict=True):
            if count:
                yield group,advanced,broader,count
    assert sum(map(sum,survivors.values())) == 0


def realized_rows(config, case, fitted, makeup):
    patterns = list(by_age(config,case))
    total_tailored = sum(n for _,a,_,n in patterns if "t" in a)
    total_makeup = sum(n for _,a,_,n in patterns if "m" in a)

    def mark(potential, share, key):
        selected = [i for i,(_,a,_,_) in enumerate(potential) if key in a]
        counts = [potential[i][-1] for i in selected]
        keep = iter(split_count(min(share,sum(counts)),counts))
        for group,a,b,n in potential:
            if key in a:
                retained = next(keep)
                if retained:
                    yield group,a,b,retained
                if retained<n:
                    yield group,a.replace(key,""),b,n-retained
            else:
                yield group,a,b,n

    patterns = list(mark(patterns,min(total_tailored,fitted),"t"))
    patterns = list(mark(patterns,min(total_makeup,makeup),"m"))
    for age,a,b,n in patterns:
        unlocked = ("c" not in a or not (case.get("no_effect") or case.get("late_launch")
                    or (case.get("restricted") and age not in config["therapy"]["fixed_cohort_labels"])))
        retained_fraction = case.get("timely_clinical_fraction",1) if "c" in a else 1
        yes = round(n*retained_fraction) if unlocked else 0
        if yes:
            yield age,a,b,yes
        if n-yes:
            assert "c" in a
            yield age,a.replace("c",""),b,n-yes


def disperse_clinical(rows):
    """Preserve each age group's four marginals while moving clinical use first
    to people outside the advanced nonclinical-pair count.
    """
    ages = dict.fromkeys(row[0] for row in rows)
    for age in ages:
        members = [(a.replace("c",""),b,n) for group,a,b,n in rows if group==age]
        clinical = sum(n for group,a,_,n in rows if group==age and "c" in a)
        for a,b,n in sorted(members,key=lambda row:len(row[0])):
            reassigned = min(clinical,n)
            if reassigned:
                yield age,a+"c",b,reassigned
                clinical -= reassigned
            if reassigned<n:
                yield age,a,b,n-reassigned


def participation_summary(config, label, members):
    totals = {field:0 for field in ("population","exercise","physically_tailored","whole_face","clinical",
                                     "broader_fit","broader_styling","broader_care","strict","all_four",
                                     "flexible","broader","nonclinical_pair","advanced_nonclinical_pair")}
    for age in config["population"]:
        counts = dict.fromkeys(totals,0)
        for group,a,b,n in members:
            if group != age:
                continue
            a,b = set(a),set(b)
            flags = {"population":True,"exercise":"e" in a,"physically_tailored":"t" in a,"whole_face":"m" in a,"clinical":"c" in a,
                     "broader_fit":"t" in b,"broader_styling":"m" in b,"broader_care":"c" in b,
                     "advanced_nonclinical_pair":len(a-{"c"})>=2,**individual_scores(a,b)}
            for field,yes in flags.items():
                counts[field] += n*yes
        assert counts["population"] == config["population"][age]
        yield {"case":label,"age":age,**counts}
        for field,n in counts.items():
            totals[field] += n
    denom = totals["population"]
    strict = totals["strict"]
    broad = totals["broader"]
    yield {"case":label,"age":"all",**totals,"strict_share":round(strict/denom,7),
           "broader_share":round(broad/denom,7),"strict_ten":10*strict>=denom,"strict_majority":2*strict>denom,
           "all_four_majority":2*totals["all_four"]>denom,"flexible_ten":10*totals["flexible"]>=denom,
           "flexible_majority":2*totals["flexible"]>denom,"broader_quarter":4*broad>=denom,"broader_majority":2*broad>denom,
           "strict_upper_bound_by_clinical_and_pair":min(totals["clinical"],totals["advanced_nonclinical_pair"]),
           "strict_overlap_frechet_lower":max(0,totals["clinical"]+totals["advanced_nonclinical_pair"]-denom)}


class Ledger:
    def __init__(self, term, initial):
        self.term = term
        self.initial = initial
        self.wc = 0
        self.cash = self.npv = -initial
        self.peak = initial

    def post(self, age, revenue, variable, fixed, capex):
        wc = revenue*self.term["working_capital"]
        change_wc = wc-self.wc
        net = revenue-variable-fixed-capex-change_wc
        self.wc = wc
        self.cash += net
        self.npv += net/(1+self.term["discount_rate"])**age
        self.peak = max(self.peak,-self.cash)
        return {k:round(v) for k,v in {"year_zero_initial_capital":self.initial,"revenue":revenue,"variable_costs":variable,
                 "fixed_costs":fixed,"new_capital":capex,"ending_working_capital":wc,"change_working_capital":change_wc,
                 "annual_cash":net,"cumulative_cash":self.cash,"cumulative_npv":self.npv,"peak_cash_need":self.peak}.items()}


def years(parameters):
    return enumerate(parameters["deployment"],1)


def fit_cash(term, offer, case, index):
    ledger = Ledger(term,offer["initial"])
    potential = expected(case["patterns"],"t",broader_only=True)
    price = offer["receipts"][index]*case.get("price_factor",1)
    for age,scale in years(case):
        year = term["first_year"]+age-1
        us = min(offer["us_sam"],round(potential*case["matching_contract_capture"]*scale))
        exports = min(offer["export_sam"],round(us*case["export_share"])) if year>=2031 else 0
        robotic = year>=case["robot_year"]
        variable = (us+exports)*(offer["unit_costs"][index] - (offer["robot_reduction"] if robotic else 0)
                                + offer["acquisition"])*case["cost_factor"]
        revenue = price*(us+term["export_price_factor"]*exports)
        fixed = offer["fixed"]*1.055**(age-1)
        yield {"year":year,"us_paired_service_people":us,"export_paired_service_people":exports,"staffed":not robotic,
               **ledger.post(age,revenue,variable,fixed,0)}


def tailoring_cash(term, offer, case, index):
    ledger = Ledger(term,offer["initial"][index])
    cells = 0
    target_adults = expected(case["patterns"],"t")
    price = offer["price"][index]*case.get("price_factor",1)
    per_pair_use = (0.70,0.80,0.91)[index]
    first_yield = offer["clean_yield"][index]-case.get("tailoring_yield_reduction",0)
    delivery_yield = first_yield+(1-first_yield)*offer["recoverable_fraction"]
    for age,scale in years(case):
        year = term["first_year"]+age-1
        robot = year>=case["robot_year"]
        minutes = offer["robot_minutes" if robot else "staffed_minutes"][index]
        people_target = round(target_adults*scale)
        us_orders = min(offer["us_sam"],ceil(people_target*2/per_pair_use))
        export_orders = min(offer["export_sam"],round(us_orders*case["export_share"])) if year>=2031 else 0
        minutes_per_launch = minutes*(1+.55*(1-first_yield))
        annual_cell_output = floor(offer["hours_per_cell"]*offer["productive_fraction"]*60*delivery_yield/minutes_per_launch)
        wanted = ceil((us_orders+export_orders)/annual_cell_output)
        # Each cell is fully equipped and certified to fill a specific annual schedule.
        max_cells = floor(offer["national_cell_limit"][index]*case.get("capacity",1))
        new_cells = max(0,min(wanted,max_cells)-cells)
        cells += new_cells
        annual_capacity = cells*annual_cell_output
        made_us = min(us_orders,annual_capacity)
        made_foreign = min(export_orders,annual_capacity-made_us)
        launched = ceil((made_us+made_foreign)/delivery_yield)
        validated_users = min(people_target,floor(made_us/2*per_pair_use))
        labor_hours = launched*minutes_per_launch/60
        variable = (launched*offer["material"]+(made_us+made_foreign)*offer["other_variable"]
                    +labor_hours*offer["staff_wage"])*case["cost_factor"]
        revenue = price*(made_us+made_foreign*term["export_price_factor"])
        fixed = (offer["fixed"][index]*1.04**(age-1) + cells*offer["site_cost_per_cell"])
        capital = new_cells*offer["plant_per_cell"][index]
        yield {"year":year,"ready_cells":cells,"new_cells":new_cells,"cell_assignment_capacity":annual_capacity,
               "clean_first_fit_yield":first_yield,"paired_use_probability":per_pair_use,"attempted_garments":launched,
               "us_completed_garments":made_us,"export_completed_garments":made_foreign,"verified_paired_us_people":validated_users,
               "incremental_labor_hours":round(labor_hours),"robotics_qualified":robot,
               **ledger.post(age,revenue,variable,fixed,capital)}


def compact_cash(term, offer, case, index):
    ledger = Ledger(term,offer["commissioning"][index])
    stock = abroad = blocks = cumulative = 0
    target = case["compact_target"]
    density = offer["target_users_per_device"][index]
    price = offer["price"][index]*case.get("price_factor",1)
    weeks = case["weeks_per_compact_user"]
    for age,scale in years(case):
        year = term["first_year"]+age-1
        robot = year>=case["robot_year"]
        retired = round(stock*offer["annual_retirement"])
        foreign_retired = round(abroad*offer["annual_retirement"])
        midpoint_start = stock-retired*offer["midyear_exit_share"]
        current_target = min(offer["us_sam_devices"],ceil(target*scale/density))
        domestic_supply = floor(offer["annual_limit"][index]*case.get("capacity",1))
        install = min(domestic_supply,max(0,ceil((current_target-midpoint_start)/offer["midyear_install_share"])),
                      offer["us_sam_devices"]-stock+retired)
        foreign_install = min(domestic_supply-install,offer["export_sam_devices"]-abroad+foreign_retired,
                              round(install*case["export_share"]) if year>=2032 else 0)
        out = install+foreign_install
        midyear = floor(midpoint_start+offer["midyear_install_share"]*install)
        us_end = stock-retired+install
        exports_end = abroad-foreign_retired+foreign_install
        need_blocks = max(blocks,ceil(out/offer["block_capacity"]))
        line_capital = (need_blocks-blocks)*offer["block_capex"]
        blocks = need_blocks
        midpoint_lot = max(offer["learning_reference"],cumulative+out/2)
        doubling = log2(midpoint_lot/offer["learning_reference"])
        factory = (offer["factory_floor"]+offer["factory_learning"]*offer["learning_ratio"]**doubling
                   -(offer["factory_robot_saving"] if robot else 0))*case["cost_factor"]
        cumulative += out
        chargeable_us = round(min(target*scale,midyear*density)*weeks*case.get("eligible_compact_fraction",1))
        chargeable_exports = round((abroad+exports_end)/2*density*weeks)
        refill_price = offer["recurring_price"][index]*case.get("price_factor",1)
        volume = chargeable_us+chargeable_exports
        cost = (out*(factory+offer["direct_fulfillment_and_warranty"])+foreign_install*offer["international_fulfillment"]
                +volume*(offer["refill_unit_cost"][index]-(offer["added_physical_robot_saving"] if robot else 0))*case["cost_factor"])
        hardware = price*(install+term["export_price_factor"]*foreign_install)
        refill = refill_price*(chargeable_us+chargeable_exports*term["export_price_factor"])
        fixed = (offer["fixed"][index]*1.05**(age-1)+blocks*1400000) if target else 0
        yield {"year":year,"midyear_us_ready":midyear,"us_installations":install,"foreign_installations":foreign_install,
               "us_retirements":retired,"us_active_end":us_end,"foreign_active_end":exports_end,"plant_annual_capacity":blocks*offer["block_capacity"],
               "equipment_user_capacity":floor(midyear*density),"us_refill_uses":chargeable_us,"export_refill_uses":chargeable_exports,
               "factory_unit_cost":round(factory,2),"unit_costed_refills":volume,"hardware_revenue":round(hardware),
               "refill_revenue":round(refill),"robotics_qualified":robot,
               **ledger.post(age,hardware+refill,cost,fixed,line_capital)}
        stock,abroad = us_end,exports_end


def clinical_cash(therapy, case):
    normal_start = therapy["high_start_year"]
    authorization_year = normal_start+1 if case.get("late_launch") else normal_start
    baseline = sum(therapy["started"])
    if case.get("restricted"):
        baseline = sum(therapy["started"][i] for i in (2,3))
    if case.get("late_launch"):
        baseline = 42010000
    baseline = round(baseline*case.get("timely_clinical_fraction",1))
    ratio = baseline/sum(therapy["started"])
    built_sites = running = pv = 0
    for age,n in enumerate([baseline]+[round(v*ratio) for v in therapy["follow_on_starts"]],1):
        year = authorization_year+age-1
        contacts = n*therapy["contacts_per_start"]
        sites = ceil(contacts/therapy["annual_site_contacts"])
        capex = max(0,sites-built_sites)*therapy["site_capex_per_peak_site"]
        built_sites = max(built_sites,sites)
        robotic = year >= case["robot_year"]
        resource_cost = (n*(therapy["high_procurement_per_start"]
                            +therapy["high_field_automated" if robotic else "high_field_staffed"])
                         +contacts*therapy["clinical_encounter"])
        public = n*therapy["public_per_start"]
        private = n*therapy["private_per_start"]
        outlay = resource_cost+capex
        gap = outlay-public-private
        running += gap
        pv += gap/(1+therapy["discount_rate"])**age
        yield {"year":year,"annual_course_contracts":n,"contacts_funded":contacts,"contact_hours":round(contacts*therapy["contact_minutes"]/60),
               "peak_committed_sites":sites,"commissioned_sites":built_sites,"qualified_robotic_logistics":robotic,"site_capex":capex,
               "clinical_and_procurement_cost":resource_cost,"total_budget":outlay,"public_funding_assumed":public,
               "insurance_funding_assumed":private,"funding_gap":gap,"cumulative_gap":running,"discounted_gap":round(pv)}


def eligibility_rows(config):
    therapy = config["therapy"]
    data = (therapy[key] for key in ("eligible","started","completed"))
    for (band,population),eligible,started,completed in zip(config["population"].items(),*data,strict=True):
        assert completed <= started <= eligible <= population
        yield {"age":band,"population":population,"within_e079_reference_ages":band in therapy["fixed_cohort_labels"],
               "scenario_lawful_eligible":eligible,"timely_starts":started,"full_year_completions":completed}


def market_rows(s):
    for name,p,qty,foreign_qty,unit in (
        ("fit_verified_pair",s["fit"]["recommended_pair"],"receipts","export_sam","yearly verified pairs"),
        ("made_or_altered_garments",s["fit"]["tailoring"],"price","export_sam","yearly delivered garments"),
        ("whole_face_hardware",s["compact"],"price","export_sam_devices","installed device positions"),
        ("single_region_assist",s["single_region"],"price","export_sam_devices","installed device positions"),
    ):
        price = p[qty][1]
        tam = p.get("us_tam",p.get("us_tam_devices"))
        sam = p.get("us_sam",p.get("us_sam_devices"))
        factor = s["term"]["export_price_factor"]
        export = p[foreign_qty]
        yield {"embodiment":name,"unit":unit,"us_tam_quantity":tam,"us_sam_quantity":sam,"non_us_sam_quantity":export,
               "price_us":price,"us_tam_value":tam*price,"us_sam_value":sam*price,"non_us_sam_value":round(export*price*factor)}
    o = s["adjacent"]["offer"]
    price = o["annual_us_fee"]
    yield {"embodiment":"neutral_fit_platform","unit":"annual site contracts","us_tam_quantity":o["us_tam"],
           "us_sam_quantity":o["us_sam"],"non_us_sam_quantity":o["export_sam"],"price_us":price,
           "us_tam_value":o["us_tam"]*price,"us_sam_value":o["us_sam"]*price,
           "non_us_sam_value":round(o["export_sam"]*price*o["export_price_fraction"])}


def sample_precision():
    actual = 139500000/270000000
    for name,point,extra_bias in (("depicted_high",actual,0),("includes_possible_false_matches",actual,.007),("exact_half",.50,0)):
        draws = 16000
        effect = 2
        variance = point*(1-point)/(draws/effect)
        margin = 1.96*variance**.5
        yield {"case":name,"estimated_share":round(point,7),"adult_responses":draws,"assumed_design_effect":effect,
               "possible_net_upward_classification_bias":extra_bias,"illustrative_lower_95_before_bias":round(point-margin,7),
               "conservative_lower_with_bias":round(point-margin-extra_bias,7),
               "majority_clears_precision_and_bias":point-margin-extra_bias>.5}


def score_at(rows, year):
    return next(r for r in rows if r["year"]==year)


def summarize(rows):
    end = rows[-1]
    return {**score_at(rows,2036),"ten_year_npv":end["cumulative_npv"],"ten_year_peak_cash":end["peak_cash_need"]}


def main():
    config = json.loads((HERE/"assumptions.json").read_text())
    term = config["term"]
    assert all(len(case["deployment"])==term["years"] for case in config["participation"].values())
    national, ages, contributors = [],[],[]
    projections = {suffix:[] for suffix in ("fit_annual","fit_summary","tailor_annual","tailor_summary","compact_annual","compact_summary",
                                            "single_region_annual","single_region_summary",
                                            "therapy_annual","therapy_summary","adjacent_annual","adjacent_summary")}

    for index,label,case in cases(config):
        fit = list(fit_cash(term,config["fit"]["recommended_pair"],case,index))
        tailor = list(tailoring_cash(term,config["fit"]["tailoring"],case,index))
        compact = list(compact_cash(term,config["compact"],case,index))
        assist = config["single_region"]
        assist_case = {**case,"compact_target":assist["target_users"][index],
                       "weeks_per_compact_user":assist["annual_paid_uses"][index],"eligible_compact_fraction":1}
        assist_book = list(compact_cash(term,assist,assist_case,index))
        for name,ledger in (("fit",fit),("tailor",tailor),("compact",compact),("single_region",assist_book)):
            projections[f"{name}_annual"].extend({"case":label,**r} for r in ledger)
            projections[f"{name}_summary"].append({"case":label,**summarize(ledger)})
        ready_tailors = score_at(tailor,2036)["verified_paired_us_people"]
        ready_makeup = floor(score_at(compact,2036)["equipment_user_capacity"]*case.get("eligible_compact_fraction",1))
        members = list(realized_rows(config,case,ready_tailors,ready_makeup))
        if case.get("dispersed"):
            members = list(disperse_clinical(members))
        partitions = list(participation_summary(config,label,members))
        national.append(partitions[-1])
        ages.extend(partitions[:-1])
        for group,advanced,broader,n in members:
            contributors.append({"case":label,"age":group,"advanced": "".join(sorted(advanced)),
                                 "broader":"".join(sorted(broader)),"adults":n})

        if index==2 and not case.get("no_effect"):
            clinical = list(clinical_cash(config["therapy"],case))
            projections["therapy_annual"].extend({"case":label,**r} for r in clinical)
            projections["therapy_summary"].append({"case":label,**score_at(clinical,2036),
                                                   "first_service_year":clinical[0]["year"],
                                                   "first_year_contracts":clinical[0]["annual_course_contracts"],
                                                   "first_year_total_budget":clinical[0]["total_budget"],
                                                   "first_year_funding_gap":clinical[0]["funding_gap"],
                                                   "ten_year_total_budget":sum(r["total_budget"] for r in clinical),
                                                   "ten_year_funding_gap":clinical[-1]["cumulative_gap"],
                                                   "ten_year_discounted_gap":clinical[-1]["discounted_gap"]})

    adjacent = config["adjacent"]
    target = 2036-adjacent["term"]["first_year"]+1
    for name,case in adjacent["cases"].items():
        us,exp = plan_account_sales(adjacent["offer"],case,target,robotics_delay=name=="robotics_delay")
        rows = list(simulate(adjacent["term"],adjacent["offer"],case,us,exp))
        projections["adjacent_annual"].extend({"case":name,**r} for r in rows)
        projections["adjacent_summary"].append({"case":name,**rows[target-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                                                 "ten_year_peak_cash":rows[-1]["peak_cash_deficit"]})

    projections.update({"participation":national,"population_by_age":ages,"overlap_cohorts":contributors,
                        "qualification":list(person_checks()),"markets":list(market_rows(config)),
                        "survey_precision":list(sample_precision()),"clinical_eligibility":list(eligibility_rows(config))})
    for name,rows in projections.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in national:
        print(row["case"],row["strict"],row["broader"],row["strict_majority"])


if __name__=="__main__":
    main()
