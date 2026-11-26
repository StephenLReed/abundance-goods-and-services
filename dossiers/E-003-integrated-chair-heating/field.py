"""Synthetic original human, paid service and same-serial crossover evidence."""

from datetime import date
from random import Random
from statistics import mean

from thermal import CLIMATES


HUMAN=(
    ("controlled_both_climates",(.85,.77),.48),
    ("point_above_half_bound_below_half",(.68,.51),.52),
    ("20_degree_preference_fails",(.81,.24),.50),
    ("distribution_uncertain_despite_positive_average",(.66,.66),.50),
    ("early_ends_retained",(.86,.78),.45),
)
HOME=(
    "both_offers_prior_valid_heating","integrated_heating_with_same_item_cooling",
    "same_item_heating_and_true_chilled_air","same_parent_branding","cold_at_one_offer",
    "limited_initial_burst","maintenance_on_originals","replacement_is_not_original",
    "replayed_configurations_differ","same_brand_other_offers","warm_and_cool_different_items",
    "only_four_original_matches","overlapping_calendar_windows_supported",
    "chiller_has_inadequate_loaded_air","cooling_evidence_after_cutoff","qualified_removable_two_zone_alternative",
)


def human_originals():
    for case,gain,variation in HUMAN:
        random=Random(42481)
        for i in range(72):
            shift=random.uniform(-variation,variation)
            for j,room in enumerate(CLIMATES):
                reference=round(random.uniform(4.8,7.6),5)
                first=bool(random.getrandbits(1))
                witnessed=not(case=="early_ends_retained" and room==18 and i%6==0)
                active=round(min(10,max(1,reference+gain[j]+shift+random.uniform(-.25,.27))),5)
                if case=="distribution_uncertain_despite_positive_average":
                    reference=5.
                    active=9. if i<42 else 1.
                yield {"case":case,"original_id":i,"room_c":room,"rh_percent":45,
                       "registered_preference":("heats_easily","conventional","cold_averse")[i%3],
                       "heater_condition_first_randomized":first,"same_loaded_chair_fit_across_conditions":True,
                       "off_comfort":reference,"on_comfort":active if witnessed else "",
                       "on_comfort_by_original_retention_rule":active if witnessed else 1,
                       "original_ends_early_or_unobserved":not witnessed}


def assess_human():
    original=list(human_originals())
    cases,by_climate=[],[]
    for case,_,_ in HUMAN:
        states=[]
        for c in CLIMATES:
            scope=[r for r in original if r["case"]==case and r["room_c"]==c]
            gain=[r["on_comfort_by_original_retention_rule"]-r["off_comfort"] for r in scope]
            random=Random(35981)
            lower=sorted(mean(random.choices(gain,k=len(gain))) for _ in range(999))[49]
            accepted=len(scope)>=60 and mean(gain)>=.5 and lower>0
            states.append(accepted)
            by_climate.append({"case":case,"room_c":c,"original_consenting_adults":len(scope),
                               "original_early_or_unobserved":sum(r["original_ends_early_or_unobserved"] for r in scope),
                               "comfort_gain_mean":round(mean(gain),6),"one_sided_95_lower_on_comfort_gain":round(lower,6),
                               "phase_passes":accepted})
        cases.append({"case":case,"both_cool_climate_comfort_gates_pass":all(states)})
    return {"comfort_original_examples":[r for r in original if r["original_id"]<7 or r["original_ends_early_or_unobserved"]],
            "comfort_by_climate":by_climate,"comfort_gates":cases}


def paid_originals(case):
    for offer in ("A","B"):
        owner=f"{offer}-unrelated-operator" if case!="same_parent_branding" else "one-parent"
        for home in range(12):
            original=f"{offer}-{home:02}"
            for use in range(24):
                witnessed=True
                serial=original
                available=True
                acceptable_scope=True
                integrated=case!="qualified_removable_two_zone_alternative"
                if case=="cold_at_one_offer" and offer=="B" and use%2:
                    acceptable_scope=False
                if case=="limited_initial_burst" and use%3==0:
                    witnessed=False
                if case=="maintenance_on_originals" and home<6 and use in (11,12):
                    available=False
                if case=="replacement_is_not_original" and offer=="A" and home<5 and use>=10:
                    serial+=".replacement"
                    available=False
                yield {"case":case,"offer":offer,"controlling_independent_entity":owner,"original_home":original,
                       "original_installed_item":original,"paid_session_observed_item":serial,"original_opportunity":use,
                       "day_in_90_day_original_period":round(use*89/23),"room_c":CLIMATES[use%2],
                       "eligible_unrelated_paid_occupant_and_home":True,"original_home_warmth_observed":witnessed,
                       "heater_program_integrated":integrated,"actual_model_independent_warmth_and_comfort_verified":acceptable_scope,
                       "original_item_available":available,"original_full_hour_delivered":
                       acceptable_scope and serial==original and available and witnessed}


def assess_homes():
    offers,conjunction,examples=[],[],[]
    for case in HOME:
        all_orig=list(paid_originals(case))
        originals=partition_offers(all_orig)
        checked=[]
        for offer,scope in originals.items():
            homes={r["original_home"] for r in scope if r["eligible_unrelated_paid_occupant_and_home"]}
            completed=sum(r["original_full_hour_delivered"] for r in scope)
            count={h:sum(r["original_home"]==h for r in scope) for h in homes}
            timing=len(homes)>=10 and min(count.values())>=20
            all_qualify=all(r["actual_model_independent_warmth_and_comfort_verified"] for r in scope)
            offered=timing and all_qualify and completed>=.9*len(scope)
            integrated=all(r["heater_program_integrated"] for r in scope)
            r={"case":case,"offer":offer,"owner":scope[0]["controlling_independent_entity"],
               "original_independent_paid_homes":len(homes),"minimum_orig_opportunities_per_home":min(count.values()),
               "whole_original_opportunities":len(scope),"actual_original_verified_thermal_delivery":completed,
               "scope_paid_integrated":offered and integrated,"scope_paid_removable_matched":offered and not integrated}
            checked.append(r)
            offers.append(r)
        independent=len({r["owner"] for r in checked})==2
        conjunction.append({"case":case,"two_unrelated_controlling_operators":independent,
                            "integrated_heat_repeatedly_paid_in_two_offers":independent and all(r["scope_paid_integrated"] for r in checked),
                            "removable_heat_repeatedly_paid_in_two_offers":independent and all(r["scope_paid_removable_matched"] for r in checked)})
        examples.extend(r for r in all_orig if r["original_home"] in {"A-00","B-05"} and r["original_opportunity"] in (0,4,10,11,12,23))
    return {"original_paid_examples":examples,"paid_offer_gates":offers,"paid_conjunction":conjunction}


def partition_offers(originals):
    return {offer:[r for r in originals if r["offer"]==offer] for offer in ("A","B")}


COMBINED=("integrated_heating_with_same_item_cooling","same_item_heating_and_true_chilled_air",
          "replayed_configurations_differ","same_brand_other_offers","warm_and_cool_different_items",
          "only_four_original_matches","overlapping_calendar_windows_supported","chiller_has_inadequate_loaded_air","cooling_evidence_after_cutoff",
          "same_parent_branding","cold_at_one_offer")


def combined_originals(case,offer):
    def key(i):
        return f"{offer}-{i:02}"
    random=Random(88242+(offer=="B"))
    registered=random.sample(range(12),8)
    refrigerated=case in {"same_item_heating_and_true_chilled_air","chiller_has_inadequate_loaded_air","overlapping_calendar_windows_supported"}
    for order,i in enumerate(registered):
        other=f"{offer}-v1"
        serial=key(i)
        cooling_offer=offer
        cool_qualified=True
        unexpired_original_heater=True
        if case=="same_brand_other_offers" and offer=="B" and order>=2:
            cooling_offer="different-contract"
        if case=="replayed_configurations_differ" and order>=2:
            other=f"{offer}-v2"
        if case=="warm_and_cool_different_items" and order>=2:
            serial=key(i)+"-replacement"
        if case=="only_four_original_matches" and offer=="B" and order>=4:
            cool_qualified=False
        cooling_start,cooling_end=date(2036,6,2),date(2036,8,30)
        if case=="overlapping_calendar_windows_supported":
            cooling_start,cooling_end=date(2036,9,15),date(2036,12,13)
        if case=="cooling_evidence_after_cutoff":
            cooling_start,cooling_end=date(2036,10,15),date(2037,1,12)
        original_cooling_window_qualifies=(cooling_end-cooling_start).days>=89 and cooling_end<=date(2036,12,31)
        if case=="cold_at_one_offer" and offer=="B" and order>=2:
            unexpired_original_heater=False
        physical_heat_removal=12.8 if cool_qualified else 6.3
        delivered_target_delta=2.7 if refrigerated else .15
        original_air_flow=2.2 if case=="chiller_has_inadequate_loaded_air" else 3.8
        real_air=refrigerated and delivered_target_delta>=2 and original_air_flow>=3 and physical_heat_removal>=10
        equivalent=(cool_qualified and original_cooling_window_qualifies and physical_heat_removal>=10 and unexpired_original_heater
                    and cooling_offer==offer and serial==key(i) and other==f"{offer}-v1")
        yield {"case":case,"registered_original_offer":offer,"claimed_cooling_offer":cooling_offer,
               "random_order_from_frozen_original_home_roster":order,"original_heated_item":key(i),"observed_cooling_item":serial,
               "validated_original_heated_configuration":f"{offer}-v1","verified_cooling_configuration":other,
               "heating_observation_window_start":"2036-10-03","heating_observation_window_end":"2036-12-31",
               "cooling_observation_window_start":cooling_start,"cooling_observation_window_end":cooling_end,
               "whole_occupied_e002_heat_removal_w":physical_heat_removal,"loaded_delivery_air_litre_s":original_air_flow,
               "loaded_flow_weighted_kelvin_below_room":delivered_target_delta,"powered_e002_heat_pump_observed":refrigerated,
               "cooling_window_qualifies":original_cooling_window_qualifies,
               "heating_proof_kept_on_original":unexpired_original_heater,"e002_independent_cooling_options_by_scope":cool_qualified,
               "below_ambient_full_loaded_e002_effect_independently_verified":real_air,
               "matches_same_qualified_original_item":equivalent,"matches_same_item_true_below_ambient":equivalent and real_air}


def assess_identity():
    cases,reports=[],[]
    for case in COMBINED:
        entry={"case":case}
        for offer in ("A","B"):
            evidence=list(combined_originals(case,offer))
            reports.extend(evidence)
            entry[f"original_items_drawn_offer_{offer}"]=len(evidence)
            entry[f"original_established_dual_items_offer_{offer}"]=sum(r["matches_same_qualified_original_item"] for r in evidence)
            entry[f"original_established_true_air_items_offer_{offer}"]=sum(r["matches_same_item_true_below_ambient"] for r in evidence)
        entry["at_least_five_original_items_for_dual_in_each_offer"]=min(entry[f"original_established_dual_items_offer_{o}"] for o in ("A","B"))>=5
        entry["at_least_five_original_items_for_true_air_in_each_offer"]=min(entry[f"original_established_true_air_items_offer_{o}"] for o in ("A","B"))>=5
        cases.append(entry)
    return {"same_item_original_evidence":reports,"same_item_offer_gates":cases}


def fixtures():
    return {**assess_human(),**assess_homes(),**assess_identity()}
