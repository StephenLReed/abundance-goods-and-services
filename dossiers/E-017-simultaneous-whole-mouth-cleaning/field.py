"""Exercise E-017 original paid-home observations and expanded fitting."""
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, timedelta

from acceptance import REGIONS, Cycle, cycle_score, reference_cycle
from clinical import examples as clinical_examples

MINIMUM = dict.fromkeys(REGIONS, 1.0)
START_YEAR = date(2036, 1, 1)
DEADLINE = date(2036, 12, 31)


@dataclass(frozen=True)
class Opportunity:
    day: int
    deployed_model: str
    fit: str
    selected_before_scoring_for_independent_timing: bool
    independent_timing_observed: bool
    observed_in_household: bool
    ordinary_acceptable: bool
    cycle: Cycle | None


@dataclass(frozen=True)
class Home:
    offer: str
    independent_control: str
    original_id: str
    registered_model: str
    registered_fit: str
    common_window_ends: date
    original_paid: bool
    ordinary_initial_assistance: bool
    unresolved_serious_harm: bool
    events: tuple[Opportunity, ...]


@dataclass(frozen=True)
class FitCohort:
    original_closed_population: str
    original_adults: int
    independently_qualified_same_mechanism: bool
    individual_and_group_evidence_available: bool


def home_score(home, scope):
    original = home.events[:20]
    groups = Counter()
    observed_independent = successful = 0
    for row in original:
        identity = row.deployed_model == home.registered_model and row.fit == home.registered_fit
        independently_seen = row.observed_in_household and row.independent_timing_observed
        if (
            len(original) == 20 and 1 <= row.day <= 90 and row.cycle is not None
            and identity and row.ordinary_acceptable
            and (not row.selected_before_scoring_for_independent_timing or independently_seen)
            and cycle_score(row.cycle, MINIMUM)[scope]
        ):
            successful += 1
            groups[(row.day-1)//30] += 1
            observed_independent += int(row.selected_before_scoring_for_independent_timing)
    return (
        home.original_paid and START_YEAR <= home.common_window_ends - timedelta(days=89)
        and home.common_window_ends <= DEADLINE
        and not home.unresolved_serious_harm and len(original) == 20 and successful >= 18
        and observed_independent >= 10 and all(groups[i] >= 1 for i in range(3))
    )


def study_score(homes, accepted_independent_clinical_offers, extra_fit=()):
    independent = {h.offer: {x.independent_control for x in homes if x.offer == h.offer} for h in homes}
    study_design = (
        len(independent) == 2 and all(len(controllers) == 1 for controllers in independent.values())
        and len(set.union(*independent.values())) == 2
        and len({h.original_id for h in homes}) == len(homes)
        and len({h.common_window_ends for h in homes}) == 1
    )

    results = {}
    for label, scope in (
        ("concurrent_paid_scope", "compact_concurrent_score"),
        ("under_one_minute_paid_scope", "strictly_under_one_minute"),
        ("matched_multistep_paid_scope", "four_minute_matched_multistep_physical_scope")
    ):
        original = [h for h in homes if home_score(h, scope)]
        per_offer = Counter(h.offer for h in original if h.offer in accepted_independent_clinical_offers)
        results[label] = (
            study_design and not any(h.unresolved_serious_harm for h in homes)
            and len(per_offer) == 2 and min(per_offer.values()) >= 2 and sum(per_offer.values()) >= 5
        )
        if label == "concurrent_paid_scope":
            results["strict_direct_use_homes"] = sum(not h.ordinary_initial_assistance for h in original)
            results["strict_initial_seating_assisted_homes"] = sum(h.ordinary_initial_assistance for h in original)
    distinct = len({g.original_closed_population for g in extra_fit}) == 2
    return {
        "independent_offers_and_original_window": study_design,
        **results,
        "ordered_multistep": results["matched_multistep_paid_scope"] and not results["concurrent_paid_scope"],
        "same_mechanism_additional_fit": results["concurrent_paid_scope"] and distinct and len(extra_fit) == 2 and all(
            g.original_adults >= 20 and g.independently_qualified_same_mechanism and g.individual_and_group_evidence_available
            for g in extra_fit
        )
    }


def original_homes():
    for maker in ("A", "B"):
        for index in range(3):
            model, fit = f"{maker}-rev1", f"predeclared-{maker}-{index}"
            rows = tuple(Opportunity(2+j*4, model, fit, j%2==0, j%2==0, j%2==0, True, reference_cycle())
                         for j in range(20))
            yield Home(maker, f"independent-{maker}", fit, model, fit, DEADLINE, True, index==2, False, rows)


def scenarios():
    homes = tuple(original_homes())
    clinical_pass = clinical_examples()["all_original_clinical_gates"]["joint_original_clinical_evidence"]
    both = {"A", "B"} if clinical_pass else set()
    fitting = (FitCohort("defined reduced hand reach", 23, True, True), FitCohort("defined accommodated anatomy", 22, True, True))
    missing = tuple(replace(h, events=(replace(h.events[0], independent_timing_observed=False), *h.events[1:])) for h in homes)
    serial = tuple(replace(h, events=tuple(
        replace(row, cycle=replace(row.cycle, hand_guided_or_finished=True)) for row in h.events
    )) for h in homes)
    replacement = tuple(replace(h, events=tuple(
        replace(row, deployed_model="new-unregistered-tray") if row.day < 12 else row for row in h.events
    )) for h in homes)
    return {
        "complete_original_scope": study_score(homes, both),
        "all_home_effects_but_one_clinical_equivalence_missing": study_score(homes, {"A"}),
        "missing_original_independent_timing_at_each_home": study_score(missing, both),
        "two_brands_shared_control": study_score(tuple(replace(h, independent_control="shared") for h in homes), both),
        "matched_multistep_with_manual_reposition": study_score(serial, both),
        "wrong_replacement_hardware_at_start": study_score(replacement, both),
        "common_window_began_in_2035": study_score(
            tuple(replace(h, common_window_ends=date(2036, 2, 1)) for h in homes), both
        ),
        "expanded_fit_on_same_mechanism": study_score(homes, both, fitting),
        "expanded_fit_only_19_adults_in_one_original_group": study_score(
            homes, both, (fitting[0], replace(fitting[1], original_adults=19))
        ),
        "one_unresolved_serious_harm_in_original_sample": study_score(
            (replace(homes[0], unresolved_serious_harm=True), *homes[1:]), both
        ),
    }
