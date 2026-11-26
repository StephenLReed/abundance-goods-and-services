"""Unmodified approved probabilities plus prospective novice-cohort scenarios."""

ROWS = (
    ("slow",22.4,1.556,.397,1.953,3.740,.231,.522,1.235,.407,.434,24.39,61.15,12.51,7.42,3.09,11.78,1.11,3.53,.17),
    ("central",36.5,6.374,.912,7.285,10.076,1.721,2.185,4.563,1.782,3.024,35.86,47.21,9.65,16.88,13.37,27.10,3.37,13.61,.93),
    ("rapid",57.9,20.656,1.534,22.190,25.560,8.527,7.315,18.712,8.066,16.149,43.96,28.13,5.71,33.54,44.10,49.24,8.27,39.90,3.93),
)


def forecast():
    headings = ("source private_capability private_led_majority fleet_led_majority total_occupied_majority trip_majority "
                "at_least_70_pct no_controls_intersection rare_instruction strict_instruction joint ordered_regional "
                "ordered_assistance ordered_other share_among_majority_and_mixed share_among_majority_and_assistance "
                "majority_given_early_broad_ai majority_otherwise joint_given_early_broad_ai joint_otherwise").split()
    yield from (dict(zip(headings,row,strict=True)) for row in ROWS)


def novice():
    groups = (
        ("base",12000000,((.06,.18,.41),(.24,.28,.53),(.70,.35,.64))),
        ("central",11800000,((.20,.12,.27),(.34,.22,.43),(.46,.33,.58))),
        ("series_high",12400000,((.78,.02,.055),(.17,.08,.155),(.05,.28,.49))),
        ("high_coverage_uneven",12400000,((.65,.03,.075),(.23,.13,.24),(.12,.31,.53))),
    )
    for case,total,values in groups:
        for label,(share,starts,intent) in zip(("reliable_non_driving_access","mixed_or_intermittent_access","persistent_coverage_gaps"),values,strict=True):
            yield {
                "case":case,"subcohort":label,"original_cohort_weight_fraction":share,"eligible_never_started_16_to_24":round(total*share),
                "conditional_first_start_fraction":starts,"conditional_expectation_yes_fraction":intent,
                "modeled_unique_first_starts":round(total*share*starts),"modeled_unique_expected_yes":round(total*share*intent),
            }


def cohort_totals():
    options = tuple(novice())
    for case in dict.fromkeys(r["case"] for r in options):
        g = [r for r in options if r["case"]==case]
        n = sum(r["eligible_never_started_16_to_24"] for r in g)
        starts = sum(r["modeled_unique_first_starts"] for r in g)
        intend = sum(r["modeled_unique_expected_yes"] for r in g)
        yield {
            "case":case,"original_novice_risk_set":n,"first_starts_any_original_program":starts,"expect_to_learn_for_everyday_trips":intend,
            "starts_fraction":round(starts/n,6),"expectation_yes_fraction":round(intend/n,6),
            "starts_under_tenth_and_expectations_under_fifth":starts*10<n and intend*5<n,
            "strict_under_five_percent_annual_starts":starts*20<n,
        }


def historical_licensure():
    for row in ((2014,.245,.449,.601,.690,26008000,39827000),(2019,.262,.472,.616,.709,26216000,38521000),
                (2021,.253,.421,.597,.683,25833000,38735000),(2023,.252,.441,.603,.684,26420000,39419000),
                (2024,.262,.444,.604,.688,26815000,40059000)):
        fields=("year","licenced_share_age_16","licenced_share_age_17","licenced_share_age_18","licenced_share_age_19",
                "licensed_16_to_24","approx_population_16_to_24")
        yield {**dict(zip(fields,row,strict=True)),"rounded_cross_section_unlicensed_proxy_not_novice":row[-1]-row[-2]}


def school_transition():
    for label,ordinary,occupational,passenger in (
        ("base",.83,.07,.06), ("central",.71,.12,.10), ("series_high",.20,.24,.44)
    ):
        schools = 2648
        remain = round(schools*ordinary)
        speciality = round(schools*occupational)
        access = round(schools*passenger)
        yield {
            "case":label,"reference_census_2023_driving_school_employer_establishments":schools,
            "existing_sites_retaining_primary_regular_novice_instruction":remain,
            "existing_sites_shifting_mainly_to_manual_specialty_or_occupational_training":speciality,
            "existing_sites_shifting_to_passenger_access_transit_and_transport_readiness":access,
            "reference_sites_exiting_or_consolidating":schools-remain-speciality-access,
            "estimated_distinct_conversion_programs_for_continuing_specialty_or_access":speciality+access,
        }
