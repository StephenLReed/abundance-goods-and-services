"""Synthetic original paid and public cohorts for E-015."""

from dataclasses import replace
from random import Random
from statistics import mean

from fixture_gate import Cycle, Transfer, assess


MAKERS = ("A","B")
CASES = (
    "same_original_units_all_scopes", "seat_underside_missing", "visible_exterior_transfer",
    "nominal_pass_but_measurement_limit_too_high", "observations_missing_in_original_homes",
    "separate_brands_with_common_control", "acceptable_physical_orders_but_paired_inference_fails",
    "interlock_failure", "unavailable_approval_in_original_offers", "only_e014_has_other_serial",
    "one_shared_pair_missed_its_combined_endpoint_on_time",
)


def configured_cycle(case,maker,home,episode,scheduled_usable=True):
    cycle=Cycle(case)
    if episode in (5,20):
        cycle=replace(cycle,actual_ready_s=127)
    if case=="seat_underside_missing" and maker=="B":
        cycle=replace(cycle,regions={k:v for k,v in cycle.regions.items() if k!="seat underside"})
    if case=="visible_exterior_transfer" and episode%8==1:
        cycle=replace(cycle,exterior={**cycle.exterior,"door control":Transfer(.0011,observed_visible_deposit=True)})
    if case=="nominal_pass_but_measurement_limit_too_high" and episode%8==1:
        cycle=replace(cycle,exterior={**cycle.exterior,"floor":Transfer(.0005,.0002,.0003)})
    if case=="interlock_failure" and maker=="B" and home==0 and episode==1:
        cycle=replace(cycle,fresh_safe_occupancy_cutoff_test=False)
    if not scheduled_usable:
        cycle=replace(cycle,actual_ready_s=None,exterior={})
    return cycle


def house_cycles(case):
    for maker in MAKERS:
        for home in range(12):
            asset=f"commissioned-{maker}-{home:02}"
            for episode in range(32):
                scheduled_usable=not (case=="observations_missing_in_original_homes" and maker=="B" and home<3)
                maker_qualified=not (case=="unavailable_approval_in_original_offers" and maker=="A")
                independently_selected_for_physical_check=(episode+3*home)%32<22
                sequence_original=episode<22
                same_e014_asset=not (case=="only_e014_has_other_serial" and maker=="A" and home<3)
                verified_e014 = episode not in (5,) and not (
                    case=="one_shared_pair_missed_its_combined_endpoint_on_time" and maker=="B" and episode in (1,8))
                x=configured_cycle(case,maker,home,episode,scheduled_usable)
                physical=assess(x)
                yield {"case":case,"maker":maker,
                       "independently_controlling_offer":"shared-company" if case=="separate_brands_with_common_control" else maker,
                       "home":f"home-{maker}-{home:02}","serial":asset,"submitted_e014_serial":asset if same_e014_asset else f"replacement-{asset}",
                       "both_paid_offers_active_on_original_installation":maker_qualified,"original_episode":episode,
                       "position_in_original_90_day_service_window":round(89*episode/31),
                       "original_independently_selected_for_physical_check":independently_selected_for_physical_check,
                       "original_user_and_fixture_sequence_in_joint_scope":sequence_original,
                       "eligible_e014_installed_using_original_serial":same_e014_asset,
                       "original_e014_user_endpoint_qualified":verified_e014,**{k:v for k,v in physical.items() if k!="case"}}


def paired_deltas(case):
    for maker in MAKERS:
        # 36 controlled ordinary challenges per offer, across 18 fixture-user blocks.
        for number in range(18):
            idx=18*MAKERS.index(maker)+number
            for episode in range(2):
                seed=(17*idx+19*episode)%100
                machine=seed<95
                professional=seed<94
                if case=="acceptable_physical_orders_but_paired_inference_fails":
                    machine=idx not in (0,1,2)
                    professional=idx not in (3,4)
                yield {"case":case,"maker":maker,"original_independent_pair_block":idx,"paired_original_challenge":episode,
                       "blinded_original_mixed_soil_or_drying_case":("rim_soil","dry_seat_contact","dried_bowl_return")[(idx+episode)%3],
                       "full_fixture_automatic_outcome":machine,"professional_matched_routine_result":professional,
                       "paired_full_automatic_minus_professional":int(machine)-int(professional)}


def paired_lower(rows):
    per_person={}
    for r in rows:
        per_person.setdefault(r["original_independent_pair_block"],[]).append(r["paired_full_automatic_minus_professional"])
    means=[mean(v) for v in per_person.values()]
    random=Random(1448)
    resampled=sorted(mean(random.choices(means,k=len(means))) for _ in range(999))
    return mean(means),resampled[49]


def household_summary(case):
    rows=list(house_cycles(case))
    comparisons=list(paired_deltas(case))
    well_controlled = all(
        len(scenarios)>=30 and sum(r["full_fixture_automatic_outcome"] for r in scenarios)>=.90*len(scenarios)
        for maker in MAKERS for scenarios in ([r for r in comparisons if r["maker"]==maker],)
    )
    change,bound=paired_lower(comparisons)
    homes=[]
    for maker in MAKERS:
        installed={r["home"] for r in rows if r["maker"]==maker}
        for name in sorted(installed):
            trial=[r for r in rows if r["home"]==name]
            inspect=[r for r in trial if r["original_independently_selected_for_physical_check"]]
            pairs=[r for r in trial if r["original_user_and_fixture_sequence_in_joint_scope"]]
            usable=(all(r["verified_safe_interlock_in_controlled_test"] for r in trial)
                    and all(r["both_paid_offers_active_on_original_installation"] for r in trial))
            timely=sum(r["timely_readiness_from_original_departure"] for r in trial)
            transfer=sum(r["original_exterior_transfer_and_detection_limit_pass"] and r["timely_readiness_from_original_departure"] for r in inspect)
            basic=sum(r["bowl_and_wand_automatic_scope"] for r in inspect)
            full=sum(r["full_fixture_automatic_verified_scope"] for r in inspect)
            # Separate independent transfer monitoring covers the original departure roster.
            transfer_events=sum(r["original_exterior_transfer_and_detection_limit_pass"]
                                for r in trial if r["eligible_original_departure"])
            roster=(usable and len(trial)>=30 and len(inspect)>=20 and timely>=.9*len(trial) and transfer_events>=.95*len(trial))
            linked=sum(r["serial"]==r["submitted_e014_serial"] and r["eligible_e014_installed_using_original_serial"]
                       and r["original_e014_user_endpoint_qualified"] and r["full_fixture_automatic_verified_scope"] for r in pairs)
            homes.append({"case":case,"maker":maker,"home":name,"original_installed_counted_departures":len(trial),
                          "original_on_time_readiness":timely,"fixed_original_physical_inspections":len(inspect),
                          "original_bowl_and_wand_verified_count":basic,"original_full_physical_verifications":full,
                          "original_readiness_and_transfer_in_inspected_set":transfer,"all_original_transfer_observations_below_limits":transfer_events,
                          "valid_safety_and_approval":usable,"original_bowl_and_wand_gate":roster and basic>=.9*len(inspect),
                          "original_full_fixture_gate":roster and full>=.9*len(inspect),
                          "original_pairs_both_fixture_and_e014":len(pairs),"original_complete_same_unit_pairs":linked,
                          "same_unit_joint_scope":roster and full>=.9*len(inspect) and len(pairs)>=20 and linked>=.9*len(pairs)})
    groups={m:[h for h in homes if h["maker"]==m] for m in MAKERS}
    enough=lambda field:all(sum(h[field] for h in group)>=10 for group in groups.values())
    independent=len({r["independently_controlling_offer"] for r in rows})>=2
    mandatory_interlocks=all(r["verified_safe_interlock_in_controlled_test"] for r in rows)
    baseline=independent and mandatory_interlocks and enough("original_bowl_and_wand_gate")
    full=baseline and well_controlled and bound>-.05 and enough("original_full_fixture_gate")
    selected=[r for r in rows if r["home"].endswith("-00")]
    return ({"case":case,"two_independently_controlled_offers":independent,"original_number_of_installed_homes":len(homes),
             "all_mandatory_original_safety_tests_pass":mandatory_interlocks,
             "paired_full_minus_routine_absolute_percentage_points":round(100*change,5),
             "one_sided_paired_cluster_lower_points":round(100*bound,5),"all_original_controlled_maker_challenges_pass_rate":well_controlled,
             "bowl_and_wand_household_service_gate":baseline,"original_full_fixture_household_scope":full,
             "same_original_paid_units_e014_and_e015":full and enough("same_unit_joint_scope")},homes,selected,comparisons)


def labor():
    for case in ("maintenance_included_where_measured","touch_up_looks_low_but_in_scope_service_changes_result","incomplete_steward_record"):
        pairs=[]
        for home in range(40):
            manual=24+home%4
            refinishing=2+home%2
            cleaning=2+home%3*.25
            supervision=.4
            repairs=.9 if case=="touch_up_looks_low_but_in_scope_service_changes_result" else .1
            resurfacing=2.4 if case=="touch_up_looks_low_but_in_scope_service_changes_result" else .15
            pairs.append((manual,refinishing+cleaning+supervision+repairs+resurfacing))
        def difference(sample):
            return 1-sum(y for _,y in sample)/sum(x for x,_ in sample)
        random=Random(4866)
        low=sorted(difference(random.choices(pairs,k=len(pairs))) for _ in range(999))[49]
        complete=case!="incomplete_steward_record"
        yield {"case":case,"original_homes":len(pairs),"original_90_day_period_included":True,
               "all_refill_maintenance_unblocking_and_supervision_included":complete,
               "ordinary_routine_human_minutes_per_week_comparator":mean(x for x,_ in pairs),
               "mechanical_service_actual_routine_minutes_per_week":mean(y for _,y in pairs),
               "paired_routine_time_reduction":difference(pairs),"original_household_cluster_one_sided_lower":low,
               "meets_original_75pct_labor_gate":complete and low>=.75}


def public():
    for case in ("two_independent_paid_public_operators","other_brand_but_same_public_operator","one_site_per_operator_unavailable",
                 "one_operator_short_on_original_sites","one_site_misses_field_acceptance","late_public_attempt_fails_safety"):
        group=[]
        for operator in MAKERS:
            site_count=4 if operator=="B" and case=="one_operator_short_on_original_sites" else 6
            for site in range(site_count):
                episodes=24
                shutdown=case=="one_site_per_operator_unavailable" and site==2
                successes=0 if shutdown else (20 if case=="one_site_misses_field_acceptance" and site==3 else 23)
                physical_interlocks=not (case=="late_public_attempt_fails_safety" and operator=="B" and site==0)
                group.append({"case":case,"original_operator":operator,
                              "controlling_entity":"shared" if case=="other_brand_but_same_public_operator" else operator,
                              "original_site":f"{operator}-{site}","ordinary_90_day_service_window":True,
                              "original_checks_retained":episodes,"verified_automatic_usable_result":successes,
                              "wand_installed_at_site":site%2==0,"all_required_safety_interlocks":physical_interlocks})
        adequate=(len({r["controlling_entity"] for r in group})>=2 and len(group)>=10
                  and all(r["all_required_safety_interlocks"] and r["original_checks_retained"]>=20
                          and r["verified_automatic_usable_result"]>=.90*r["original_checks_retained"] for r in group)
                  and all(sum(r["original_operator"]==m for r in group)>=5
                          and sum(r["original_checks_retained"] for r in group if r["original_operator"]==m)>=100 for m in MAKERS))
        for row in group:
            yield {**row,"uniform_original_public_program_qualification":adequate}


def fixtures():
    outputs={"household_service_gates":[],"original_home_denominators":[],"original_departure_examples":[],"blinded_paired_examples":[]}
    for name in CASES:
        for key,element in zip(outputs,household_summary(name),strict=True):
            outputs[key].extend(element if isinstance(element,list) else [element])
    return {**outputs,"routine_labor_original_comparison":list(labor()),"original_public_site_scope":list(public())}
