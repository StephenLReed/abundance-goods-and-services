"""Physical stock balancing and U.S. access-funding sensitivities for E-007."""

from collections import defaultdict
from math import ceil, floor, log2


def yearly_groups(rows):
    output = defaultdict(list)
    for row in rows:
        output[row["case"],row["year"]].append(row)
    return dict(sorted(output.items()))


def unit_reconciliation(rows):
    # Extra concurrent home items remain separate from first or replacement home access.
    terms = {
        "base": (.10,.04,.04,.42,.91), "central": (.14,.045,.06,.56,.955),
        "series_high": (.20,.055,.11,.64,.980),
    }
    for (case,year), ranks in yearly_groups(rows).items():
        desired_reuse, replacement, secondary, recovered, yield_rate = terms[case]
        active = sum(r["distinct_active_homes_at_year_end"] for r in ranks)
        still = sum(r["still_active_same_or_replaced_primary_item"] for r in ranks)
        new = sum(r["first_or_renewed_qualification_of_prior_nonactive_homes"] for r in ranks)
        losses = sum(r["removed_from_active_or_left_rank"] for r in ranks)
        replacement_units = ceil(still * replacement)
        additional_units = ceil(new * secondary)
        gross = new + replacement_units + additional_units
        verified_former_home_removals = floor(losses * recovered)
        preserved_external_donor_pool = floor(additional_units * .75)
        available_releases = verified_former_home_removals + preserved_external_donor_pool
        reused = min(available_releases,floor(gross * desired_reuse))
        virgin = gross - reused
        yield {"case":case,"year":year,"distinct_active_homes_end":active,"first_or_renewed_qualified_homes":new,
               "replacement_items_for_existing_qualifying_homes":replacement_units,"extra_units_without_increment_to_home_count":additional_units,
               "gross_new_or_recognized_reissued_units_required":gross,"verified_returns_from_removed_households":verified_former_home_removals,
               "externally_evidenced_donor_release_allowance_to_validate":preserved_external_donor_pool,
               "legitimate_reissues_with_no_double_home_credit":reused,"required_post_yield_virgin_chairs":virgin,
               "verified_manufacturing_yield":yield_rate,"started_factory_chairs_required":ceil(virgin / yield_rate)}


REAL_SPEND_BY_FIFTH = (37935,51405,68983,92250,159512)


def affordability():
    for name,price,service in (("mass_access",450,40),("direct_premium",950,75),("premium_stress",2200,140),
                               ("refurbished",270,52),("manual_matched_reference",240,25)):
        for term in (5,7,10):
            for rate in (.025,.05,.10):
                factor = rate / (1 - (1 + rate)**(-term))
                equivalent = price * factor + service
                for rank,spent in enumerate(REAL_SPEND_BY_FIFTH,1):
                    yield {"offer":name,"installed_purchase_price":price,"annual_service":service,"useful_years":term,
                           "real_discount_rate":rate,"annual_equivalent_expense":round(equivalent,6),
                           "income_rank_fifth":rank,"observed_avg_consumer_unit_spend_2025":spent,
                           "share_of_2025_total_consumer_unit_spend":equivalent/spent}


def learning_curve():
    for floor_cost in (135,170,225):
        for progress in (.85,.90,.95):
            for cumulative in (1,4,16,64,128):
                learned_work = 400 * progress ** log2(cumulative)
                yield {"millions_of_cumulative_qualifying_units":cumulative,"progress_ratio_each_doubling":progress,
                       "experience_sensitive_cost_at_one_million":400,"retained_delivery_and_service_floor":floor_cost,
                       "modeled_delivered_cost_before_separate_service":learned_work + floor_cost}


def line_equivalents(physical_flows):
    high = [r for r in physical_flows if r["case"] == "series_high"]
    critical = max(high, key=lambda r: r["started_factory_chairs_required"])
    for label, seconds, hours, days, uptime, invested in (
        ("conventional_trained_line", 50, 16, 290, .75, 32_000_000),
        ("qualified_robotic_reference_line", 30, 20, 300, .83, 47_000_000),
        ("fast_replicated_qualified_line", 21, 22, 320, .88, 60_000_000),
    ):
        available_starts = floor(3600 * hours * days * uptime / seconds)
        minimum_lines = ceil(critical["started_factory_chairs_required"] / available_starts)
        yield {"physical_line_case":label,"peak_required_year":critical["year"],
               "whole_us_peak_annual_starts":critical["started_factory_chairs_required"],
               "rated_seconds_between_starts":seconds,"operating_hours_per_day":hours,"operating_days_per_year":days,
               "fraction_of_rated_shift_time_effective":uptime,"verified_annual_starts_per_line_if_assumptions_hold":available_starts,
               "parallel_line_equivalents":minimum_lines,"illustrative_installed_cost_per_line":invested,
               "illustrative_line_investment_before_land_and_common_networks":minimum_lines * invested}


def support_requirements(adoption):
    relevant = [r for r in adoption if r["case"] == "series_high" and r["income_rank_fifth"] in (1,2)]
    retention = .95
    previous = [0,0]
    for (case,year), rows in yearly_groups(relevant).items():
        without_terms = (.51,.63)
        for r,without in zip(rows,without_terms,strict=True):
            i = r["income_rank_fifth"]-1
            model_ratio = without / (.734,.76)[i]
            homes = r["distinct_active_homes_at_year_end"]
            counterfactual = round(homes * model_ratio)
            gap = homes - counterfactual
            starts = max(0,ceil(gap - previous[i] * retention))
            previous[i] = gap
            required_for_cutoff = max(0,ceil(.70*r["original_occupied_rank_frame"]) - counterfactual)
            yield {"year":year,"income_rank_fifth":i+1,"required_qualified_in_series_high":homes,
                   "modeled_without_furnishing_and_public_support":counterfactual,
                   "unfilled_homes_for_70_percent_from_counterfactual":required_for_cutoff if year == 2036 else "",
                   "incremental_qualified_active_homes_to_support":gap,"new_or_retained_successful_new_starts_needed":starts,
                   "annual_qualification_retention":retention}
    # Keep the ten-year sponsor budget independent of the nine-year original acceptance window.
    for year in (2037,):
        for rank,old in enumerate(previous,1):
            active = ceil(old * 1.007)
            yield {"year":year,"income_rank_fifth":rank,"required_qualified_in_series_high":"",
                   "modeled_without_furnishing_and_public_support":"","unfilled_homes_for_70_percent_from_counterfactual":"",
                   "incremental_qualified_active_homes_to_support":active,
                   "new_or_retained_successful_new_starts_needed":max(0,ceil(active - old*retention)),
                   "annual_qualification_retention":retention}


def support_cash(rows):
    for name,offer_cost,qualified_initial,active_cost,conversion,admin in (
        ("targeted_voucher",25,135,36,.62,.07),
        ("furnished_access",34,175,62,.78,.09),
        ("high_full_service",54,285,85,.72,.13),
    ):
        total = npv = 0
        for year in range(2028,2038):
            matched = [r for r in rows if r["year"] == year]
            active = sum(r["incremental_qualified_active_homes_to_support"] for r in matched)
            starts = sum(r["new_or_retained_successful_new_starts_needed"] for r in matched)
            offers = ceil(starts / conversion)
            funds = offers * offer_cost + starts * qualified_initial + active * active_cost
            funds = round(funds * (1 + admin))
            total += funds
            npv += funds / 1.12 ** (year - 2027)
            yield {"funding_case":name,"year":year,"independently_qualified_incremental_homes":active,
                   "new_successful_starts_before_retained_stock":starts,"assumed_net_conversion_of_funded_offers":conversion,
                   "eligible_households_contacted_and_offered_in_year":offers,"annual_real_2026_sponsor_cash":funds,
                   "sponsor_cash_per_incremental_active_home":round(funds / active,2) if active else "",
                   "total_real_budget_to_date":total,"discounted_12pct_2027_budget_to_date":round(npv)}
