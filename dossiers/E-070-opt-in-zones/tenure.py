"""Apply fixed-cohort affordability, benefit availability and site-scale tests."""

from dataclasses import dataclass, replace
from math import sqrt

MONTHS = tuple([f"2035-{i:02}" for i in (10, 11, 12)] + [f"2036-{i:02}" for i in range(1, 10)])


def inherited(config):
    result = {}
    for name, changes in config.items():
        result[name] = {**result.get(changes.get("inherit"), {}), **changes}
    return result


@dataclass(frozen=True)
class HouseholdMonth:
    enrolled_full: bool
    essential_cash_before_assistance: int
    verified_usable_assistance: int
    nonlabor_cash: int
    labor_income: int
    new_borrowing_for_essentials: int
    net_accessible_financial_draw: int
    dwelling_stable: bool
    sold_primary_home: bool
    independently_verified: bool

    def cash_suffices(self):
        return (
            self.enrolled_full and self.dwelling_stable and not self.sold_primary_home
            and self.independently_verified and not self.labor_income and not self.new_borrowing_for_essentials
            and self.nonlabor_cash + self.verified_usable_assistance + self.net_accessible_financial_draw
            >= self.essential_cash_before_assistance
        )


def eligible_window(months, start_assets, basic_need):
    eligible_capital = max(0, start_assets - 3 * basic_need)
    # Any contiguous nine-month window must independently hold both needs and the prorated asset cap.
    ceiling = eligible_capital * .03 * 9 / 12
    for index in range(len(months)-8):
        window = months[index:index+9]
        if all(m.cash_suffices() for m in window) and sum(m.net_accessible_financial_draw for m in window) <= ceiling:
            return index + 1
    return None


def records(name, local_need):
    basic = HouseholdMonth(True, local_need, local_need-860, 860, 0, 0, 0, True, False, True)
    original_assets = 40500
    seq = [basic] * 12
    if name == "lawful_small_draw":
        seq = [replace(m, nonlabor_cash=827, net_accessible_financial_draw=33) for m in seq]
    if name == "asset_reserve_breached":
        seq = [replace(m, nonlabor_cash=800, net_accessible_financial_draw=60) for m in seq]
        original_assets = 10000
    if name == "high_draw_exceeds_cap":
        seq = [replace(m, nonlabor_cash=700, net_accessible_financial_draw=160) for m in seq]
    if name == "wages_break_every_window":
        seq[5] = replace(seq[5], labor_income=150)
    if name == "credit_fills_persistent_gap":
        seq = [replace(m, nonlabor_cash=810, new_borrowing_for_essentials=50) for m in seq]
    if name == "needs_unmet":
        seq = [replace(m, nonlabor_cash=790) for m in seq]
    if name == "initial_cohort_exits":
        seq = [replace(m, enrolled_full=False) if i >= 6 else m for i,m in enumerate(seq)]
    if name == "incomplete_records":
        seq = [replace(m, independently_verified=False) if i >= 4 else m for i,m in enumerate(seq)]
    if name == "sale_of_primary_home":
        seq[5] = replace(seq[5], sold_primary_home=True)
    if name == "lawful_window_after_last_wages":
        seq = [replace(m, labor_income=120) if i < 3 else m for i,m in enumerate(seq)]
    return original_assets, seq


def receipt_examples(essential_need):
    for name in ("steady_no_wage","lawful_small_draw","asset_reserve_breached","high_draw_exceeds_cap",
                 "wages_break_every_window","credit_fills_persistent_gap","needs_unmet","initial_cohort_exits",
                 "incomplete_records","sale_of_primary_home","lawful_window_after_last_wages"):
        assets, row = records(name, essential_need)
        window = eligible_window(row, assets, essential_need)
        yield {
            "case":name,"complete_observed_need_months":sum(r.cash_suffices() for r in row),
            "starting_accessible_assets":assets,"three_month_reserve":essential_need*3,
            "nine_month_permitted_draw":round(max(0,assets-essential_need*3)*.03*9/12,2),
            "regular_nine_month_asset_draw":sum(r.net_accessible_financial_draw for r in row[:9]),
            "first_confirmed_window_start": MONTHS[window-1] if window else "",
            "original_household_qualifies":bool(window),
        }


def invitation_comparisons():
    """Separate an invitation effect from incomplete observation and selection."""
    for name, offered_yes, comparison_yes, offered_missing, comparison_missing in (
        ("each_arm_observed", 260, 177, 0, 0),
        ("selective_under_observation", 260, 177, 80, 85),
    ):
        size = 800
        treated, control = offered_yes/size, comparison_yes/size
        difference = treated - control
        sampling_margin = 1.96 * sqrt((treated*(1-treated)+control*(1-control))/size)
        yield {
            "scenario": name, "original_invited": size, "original_usual_access": size,
            "confirmed_invited": offered_yes, "confirmed_usual_access": comparison_yes,
            "missing_invited": offered_missing, "missing_usual_access": comparison_missing,
            "confirmed_share_difference": round(difference, 6),
            "illustrative_full_observation_nominal_95_lower": round(difference-sampling_margin, 6) if not (offered_missing or comparison_missing) else "",
            "missingness_bound_lower": round(difference-comparison_missing/size, 6),
            "missingness_bound_upper": round(difference+offered_missing/size, 6),
        }


def review_sites(settings):
    gate, monthly, traits, summary = [], [], [], []
    local_need = settings["fixture_basic_need_2026"]
    for name, case in inherited(settings["cases"]).items():
        enrollment, tested_sites = {}, []
        for index, occupants in enumerate(case["sites"]):
            site = f"site-{index+1}"
            initial_cohort = round(occupants*case["head_share"])
            enrollment[site] = []
            volume_factor = case.get("site_affordability_multipliers", [1]*len(case["sites"]))[index]
            permanent = round(initial_cohort * case["qualifying_profile_fraction"] * volume_factor)
            allowed_draw = round(initial_cohort * case["draw_profile_fraction"] * volume_factor)
            exits = round(initial_cohort*.08)
            missing = round(initial_cohort*case.get("missing_profile_fraction", .018))
            group_counts = {
                "steady_no_wage": permanent, "lawful_small_draw": allowed_draw, "initial_cohort_exits": exits,
                "incomplete_records": missing,
                "wages_break_every_window": initial_cohort-permanent-allowed_draw-exits-missing
            }
            confirmed = 0
            for kind, weight in group_counts.items():
                assets, windows = records(kind, local_need)
                qualification = eligible_window(windows, assets, local_need)
                if qualification:
                    confirmed += weight
                traits.append({
                    "case":name, "site":site, "profile":kind, "october_fixed_working_head_households":weight,
                    "qualifying_nine_month_window":MONTHS[qualification-1] if qualification else "",
                    "confirmed_households":weight if qualification else 0,
                })
            for i, m in enumerate(MONTHS):
                occupied = occupants+(i % 4)*2
                if case.get("site_dip") and index==2 and i==6:
                    occupied = 420
                eligible_hh = round(occupied*case["head_share"])
                row = {
                    "case": name,"site":site,"month":m,"occupied_households":occupied,
                    "working_age_head_households":eligible_hh,
                    "documented_five_service_household_months":round(occupied*case["matched_five"]),
                    "documented_housing_and_three_more_months":round(occupied*case["matched_four"]),
                    "original_october_cohort_exit_count_cumulative": exits if i>=6 else 0,
                }
                monthly.append(row)
                enrollment[site].append(row)
            recorded = enrollment[site]
            weighed_five = sum(r["documented_five_service_household_months"] for r in recorded)/sum(r["occupied_households"] for r in recorded)
            weighed_four = sum(r["documented_housing_and_three_more_months"] for r in recorded)/sum(r["occupied_households"] for r in recorded)
            affordable_entry = case.get("upfront_ratio", .35) <= 1 or case.get("waiver", False)
            right = (
                affordable_entry and not case.get("work_required") and not case.get("exit_penalty")
                and not case.get("age_only_entry") and case.get("verified_support_at_zero_earnings", True)
            )
            legal_continuing = case["continuing"]
            working = all(r["working_age_head_households"]*2>=r["occupied_households"] for r in recorded)
            scale = min(r["occupied_households"] for r in recorded)
            strict_site = right and working and weighed_five>=.8 and legal_continuing
            local = {
                "case":name,"site":site,"governance":"common" if case.get("common_control") else site,
                "unpenalized_exit_and_eligible_contract":bool(right),"continuing_qualified_funding":legal_continuing,
                "assistance_continues_at_zero_earnings":case.get("verified_support_at_zero_earnings", True),
                "minimum_month_occupied":scale,"working_head_half_each_month":working,
                "joint_five_household_month_coverage":round(weighed_five,7),"joint_four_household_month_coverage":round(weighed_four,7),
                "original_october_working_head_households":initial_cohort,
                "known_early_exits_in_denominator":exits,"missing_in_original_denominator":missing,
                "verified_nine_month_households":confirmed,"confirmed_share":round(confirmed/initial_cohort,7),
                "plausible_upper_share":round((confirmed+missing)/initial_cohort,7),
                "strict_available_contract_and_access":bool(strict_site),
                "strict_household_outcome":bool(strict_site and confirmed*5>=initial_cohort),
                "possible_household_outcome":bool(strict_site and (confirmed+missing)*5>=initial_cohort),
                "alternative_network_site":legal_continuing and weighed_four>=.8,
            }
            gate.append(local)
            tested_sites.append(local)

        def scaled(scored_field):
            independent = {}
            for site in tested_sites:
                if site["minimum_month_occupied"]<500 or not site[scored_field]:
                    continue
                current = independent.get(site["governance"])
                if current is None or site["minimum_month_occupied"]>current["minimum_month_occupied"]:
                    independent[site["governance"]] = site
            if len(independent)<3:
                return False, len(independent), 0
            selected = [enrollment[site["site"]] for site in independent.values()]
            smallest = min(sum(data["occupied_households"] for data in month) for month in zip(*selected, strict=True))
            return smallest>=3000,len(independent),smallest

        original, n, total = scaled("strict_household_outcome")
        optimistic, _, _ = scaled("possible_household_outcome")
        pilot = any(s["minimum_month_occupied"]>=300 and s["strict_household_outcome"] for s in tested_sites)
        network, _, network_total = scaled("alternative_network_site")
        portable = case.get("portable_additional",0)>=25000 and case.get("portable_amount_real_2025",0)>=300
        verdict = ("full" if original else "full_unresolved" if optimistic else "strict_pilot" if pilot
                   else "residential_network" if network else "portable_expansion" if portable else "residual")
        summary.append({
            "case":name,"possible_full":optimistic,"full":original,"strict_pilot_scale_documented":pilot,"network_alternative":network,
            "portable_expansion":portable,"sites_independent_and_full_outcomes":n,"min_monthly_occupancy_strict_sites":total,
            "min_monthly_occupancy_network_sites":network_total,
            "all_sites_october_working_head_cohorts":sum(s["original_october_working_head_households"] for s in tested_sites),
            "all_sites_verified_households_maintaining_needs":sum(s["verified_nine_month_households"] for s in tested_sites),
            "ordered_outcome":verdict,
        })
    return monthly,traits,gate,summary
