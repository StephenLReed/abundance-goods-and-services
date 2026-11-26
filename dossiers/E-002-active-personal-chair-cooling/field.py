"""Matched original occupants, paid homes, and separate reset evidence."""

from random import Random
from statistics import mean

from thermal import CLIMATES


CHAMBER_PROFILES=(
    ("independent_both_climates",(.80,.73),.46),
    ("modest_gain_positive_bound",(.62,.49),.52),
    ("warm_humid_discomfort",(.79,.26),.44),
    ("positive_point_uncertain",(.68,.58),3.2),
    ("early_withdrawals_retained",(.83,.73),.45),
)


def human_originals():
    for name,benefit,variation in CHAMBER_PROFILES:
        random=Random(631752)
        for person in range(72):
            originally_warm_tolerance=("warm_averse","moderate","draft_averse")[person%3]
            trend=random.uniform(-variation,variation)
            for j,(room_c,humidity) in enumerate(CLIMATES):
                reference=round(random.uniform(4.8,7.8),5)
                assigned_active_first=bool(random.getrandbits(1))
                measured=not(name=="early_withdrawals_retained" and j==1 and person%7==1)
                active=round(min(10,max(1,reference+benefit[j]+trend+random.uniform(-.27,.27))),5) if measured else None
                if name=="positive_point_uncertain":
                    reference=5.
                    active=9. if person<42 else 1.
                yield {"case":name,"original_person":person,"climate_room_c":room_c,"climate_rh_percent":humidity,
                       "draft_or_warmth_preference":originally_warm_tolerance,"active_condition_first_randomized":assigned_active_first,
                       "identical_thermally_inactive_comfort":reference,"active_condition_comfort":active if measured else "",
                       "comfort_for_all_originals":active if measured else 1,"original_occupied_interval_observed":measured,
                       "observed_early_departure":not measured}


def human_results():
    originals=list(human_originals())
    results,summary=[],[]
    for case,_,_ in CHAMBER_PROFILES:
        ok=True
        for temp,humid in CLIMATES:
            g=[r for r in originals if r["case"]==case and r["climate_room_c"]==temp and r["climate_rh_percent"]==humid]
            diffs=[r["comfort_for_all_originals"]-r["identical_thermally_inactive_comfort"] for r in g]
            b=Random(22428)
            lower=sorted(mean(b.choices(diffs,k=len(diffs))) for _ in range(999))[49]
            point=mean(diffs)
            qualifies=len(g)>=60 and point>=.5 and lower>0
            results.append({"case":case,"room_c":temp,"room_rh_percent":humid,"original_enrolled_adults":len(g),
                            "early_original_departures":sum(r["observed_early_departure"] for r in g),
                            "mean_10pt_comfort_improvement":round(point,6),"one_sided_95_comfort_gain_lower":round(lower,6),
                            "at_least_half_point_and_positive_lower":qualifies})
            ok=ok and qualifies
        summary.append({"case":case,"can_score_both_original_climates":ok})
    return {"paired_human_by_climate":results,"paired_human_gates":summary,
            "paired_human_original_examples":[r for r in originals if r["original_person"]<8 or r["observed_early_departure"]]}


PAID=(
    "two_independent_integrated_offers","two_independent_below_ambient_offers","two_independent_vapor_compression_offers","one_supplier_two_relabels",
    "returned_hardware_replaced_in_originals","non_supported_warm_humid_at_second_offer",
    "initial_burst_only","original_supplied_but_unverified","withdrew_without_removing_originals",
    "conditions_pass_same_window_latent_pair","conditions_pass_latent_storage_without_perforated_air",
    "two_independent_separated_alternatives","two_independent_separate_fans",
)


def paid_originals(case):
    for offer in ("A","B"):
        owner=f"{offer}-controller" if case!="one_supplier_two_relabels" else "same-controller"
        for household in range(12):
            for i in range(24):
                climate=CLIMATES[i%2]
                original=f"{offer}-{household}"
                still_original=True
                delivered=True
                observed=True
                ambient_scope=not(case=="non_supported_warm_humid_at_second_offer" and offer=="B" and climate[0]==30)
                integrated=case not in {"two_independent_separated_alternatives","two_independent_separate_fans"}
                same_device_and_comfort=ambient_scope
                vapor=case=="two_independent_vapor_compression_offers"
                cold=vapor or case in {"two_independent_below_ambient_offers","two_independent_separated_alternatives"}
                combined=case=="conditions_pass_same_window_latent_pair"
                latent=combined or case=="conditions_pass_latent_storage_without_perforated_air"
                if case=="returned_hardware_replaced_in_originals" and household<4 and i>=11:
                    still_original=delivered=False
                if case=="initial_burst_only" and i%4==0:
                    delivered=False
                if case=="original_supplied_but_unverified" and offer=="A" and i in (4,7,9,17,22):
                    observed=False
                if case=="withdrew_without_removing_originals" and offer=="B" and household<4 and i>=8:
                    observed=delivered=False
                recognized=observed and delivered and still_original and ambient_scope
                yield {"case":case,"offer":offer,"controlling_supplier":owner,"original_home":original,
                       "original_opportunity":i,"day_in_fixed_window":round(i*89/23),"room_c":climate[0],"room_rh_percent":climate[1],
                       "independent_market_paid":True,"required_original_opportunity":True,"independently_observed":observed,
                       "offered_chair_remains_original":still_original,"paired_physical_and_human_evidence_for_same_model":same_device_and_comfort,
                       "actual_60_minute_delivered_cooling_verifies":recognized,"original_furniture_integrated_thermal_device":integrated,
                       "below_ambient_with_flow_and_heat_effect_verified_same_time":recognized and cold,
                       "qualified_vapor_cycle_evidence_in_use":recognized and vapor,
                       "metered_latent_cooling_with_reuse_verified":recognized and latent,
                       "combined_forced_air_and_latent_cycle_verified_in_original":recognized and combined}


def paid_results():
    scores,summary,examples=[],[],[]
    for case in PAID:
        originals=list(paid_originals(case))
        active_scopes=[]
        for offer in ("A","B"):
            group=[r for r in originals if r["offer"]==offer]
            owners={r["original_home"] for r in group if r["independent_market_paid"]}
            original_occurrence_threshold=all(
                sum(r["original_home"]==home for r in group)>=20 for home in owners)
            pass_phys=sum(r["actual_60_minute_delivered_cooling_verifies"] for r in group)
            cold=sum(r["below_ambient_with_flow_and_heat_effect_verified_same_time"] for r in group)
            combined=sum(r["combined_forced_air_and_latent_cycle_verified_in_original"] for r in group)
            vapor=sum(r["qualified_vapor_cycle_evidence_in_use"] for r in group)
            latent=sum(r["metered_latent_cooling_with_reuse_verified"] for r in group)
            integrated=all(r["original_furniture_integrated_thermal_device"] for r in group)
            base=(len(owners)>=10 and original_occurrence_threshold and pass_phys>=.90*len(group)
                  and all(r["paired_physical_and_human_evidence_for_same_model"] for r in group))
            entry={"case":case,"offer":offer,"controlling_supplier":group[0]["controlling_supplier"],"original_independent_paid_homes":len(owners),
                   "every_original_home_meets_20_opportunities":original_occurrence_threshold,"original_opportunities":len(group),
                   "observed_full_delivered_cooling":pass_phys,"same_interval_with_true_conditioned_air":cold,
                   "same_interval_with_combined_storage_and_air":combined,"verified_vapor_originals":vapor,
                   "verified_latent_originals":latent,"qualifies_physical_and_user_scope":base,
                   "pass_integrated_core":base and integrated,"pass_integrated_air":base and integrated and cold>=.90*len(group),
                   "pass_integrated_vapor":base and integrated and vapor>=.90*len(group),
                   "pass_integrated_latent":base and integrated and latent>=.90*len(group),
                   "pass_integrated_canon_latent_pair":base and integrated and combined>=.90*len(group),
                   "pass_separate_ventilation_equivalent":base and case=="two_independent_separate_fans",
                   "pass_separate_air_equivalent":base and not integrated and cold>=.90*len(group)}
            scores.append(entry)
            active_scopes.append(entry)
        independent=len({r["controlling_supplier"] for r in active_scopes})>=2
        keys=("pass_integrated_core","pass_integrated_air","pass_integrated_vapor","pass_integrated_latent",
              "pass_integrated_canon_latent_pair","pass_separate_ventilation_equivalent","pass_separate_air_equivalent")
        summary.append({"case":case,"two_independent_controlling_suppliers":independent,
                        **{k:independent and all(r[k] for r in active_scopes) for k in keys}})
        examples.extend(r for r in originals if r["original_home"] in {"A-0","B-0"} and r["original_opportunity"] in (0,7,8,11,17,23))
    return {"home_offer_gates":scores,"home_joint_gates":summary,"home_original_examples":examples}


def verified_reset():
    for title,good_heat,actual_wh,where,day2,initial in (
        ("locally_verified_recharge",13.5,27.0,"approved_countertop_station",True,True),
        ("offsite_and_returned",15.2,31.0,"independent_service_room",True,True),
        ("fan_plus_spent_phase_change",0,22.0,"approved_countertop_station",True,True),
        ("meter_missing_or_reset_unverified",13.8,None,"unwitnessed",True,True),
        ("overnight_resume_fails",15.2,24.0,"approved_countertop_station",False,True),
        ("future_capacity_without_original_use",12,21.0,"approved_countertop_station",True,False),
    ):
        yield {"case":title,"observed_incremental_latent_capacity_used_wh_vs_spent":good_heat,
               "actual_electricity_to_recharge_wh":actual_wh if actual_wh is not None else "",
               "reset_location":where,"verified_next_day_original_scope":day2,"original_occupied_full_hour_observed":initial,
               "verified_finite_latent_cycle":good_heat>0 and actual_wh is not None and day2 and initial}


def fixtures():
    return {**human_results(),**paid_results(),"latent_recharge_observations":list(verified_reset())}
