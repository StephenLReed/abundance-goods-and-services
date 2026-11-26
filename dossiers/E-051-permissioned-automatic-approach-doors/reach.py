"""Separate installed stock, original approaches, and weighted evidence."""

from collections import defaultdict
from math import ceil, log, prod
from random import Random
from statistics import NormalDist

from field import SETTINGS


# One main entry per occupied dwelling. Office doors, public doors, vehicle scopes and hangar pedestrian doors are separate.
FRAME={
    "residence":(("detached",91000000,3.5),("attached_or_manufactured",17000000,3.2),("unit_room_or_hall_entrance",37000000,3.1)),
    "workplace":(("office",2850000,34),("credentialed_industrial_institutional",3650000,26),("small_workspace",2670000,10)),
    "public":(("frequent_retail_transit",4650000,182),("health_education_civic",6190000,115),("local_low_traffic",8100000,42)),
    "vehicle":(("personal_light_vehicle",258000000,2.4),("authorized_shared_and_fleet",25000000,4.4)),
    "hangar":(("busy_staffed_civilian",54000,9.8),("small_general_aviation",146000,2.1)),
}
# Fractions of physical stock fitted and qualifying within the specific declared use scope.
FITTED={
    "base":((.073,.05,.036),(.28,.22,.08),(.60,.47,.274),(.039,.08),(.185,.054)),
    "central":((.224,.17,.128),(.54,.44,.23),(.76,.65,.45),(.11,.23),(.46,.205)),
    "series_high":((.975,.947,.951),(.99,.97,.94),(.996,.985,.956),(.948,.974),(.975,.944)),
}
JOINT_FACTORS={
    "base":(.90,.93,.94),"central":(.95,.97,.97),"series_high":(.991,.991,.991)
}


def planning():
    estimates,subtypes=[],[]
    for case,rows in FITTED.items():
        for setting,fitted in zip(SETTINGS,rows):
            total_units=sum(units for _,units,_ in FRAME[setting])
            encounters=sum(units*per_day*90 for _,units,per_day in FRAME[setting])
            units_fitted=sum(round(units*f) for (_,units,_),f in zip(FRAME[setting],fitted))
            use_availability,independent_fit_fallback,actual_first=JOINT_FACTORS[case]
            conditional=use_availability*independent_fit_fallback*actual_first
            treated=0.
            for (name,units,daily),share in zip(FRAME[setting],fitted):
                e=units*daily*90
                treated+=e*share
                subtypes.append({"case":case,"setting":setting,"portal_subtype":name,"total_portal_or_vehicle_stock":units,
                                 "typical_authorized_approaches_per_day_including_zeros":daily,"quarterly_original_approaches":round(e),
                                 "fitted_portal_or_vehicle_share":share,"fitted_stock":round(units*share),
                                 "case_qualified_approaches":round(e*share*conditional)})
            estimates.append({"case":case,"setting":setting,"total_units":total_units,"fitted_units":units_fitted,
                              "original_q4_approaches":round(encounters),"first_approaches_at_fitted_units":round(treated),
                              "operability_and_opt_in_given_fit":use_availability,"independent_fallback_and_negatives_given_active":independent_fit_fallback,
                              "opening_first_success_given_eligible_fitted_path":actual_first,"verified_approach_share":round(treated*conditional/encounters,9),
                              "verified_q4_approaches":round(treated*conditional),"source_25_percent_point_case_units":ceil(encounters*.25),
                              "source_90_percent_point_case_units":ceil(encounters*.90)})
    return estimates,subtypes


def backcast(plans):
    period={setting:ratios for setting,ratios in zip(SETTINGS,(
        (.10,.26,.58,1),(.25,.46,.72,1),(.37,.57,.79,1),(.08,.21,.48,1),(.20,.39,.65,1)
    ))}
    for row in plans:
        if row["case"]!="series_high":
            continue
        setting=row["setting"]
        for retention in (.965,.985,.995):
            previous=0
            for year,ratio in zip((2030,2032,2034,2036),period[setting]):
                target=round(row["fitted_units"]*ratio)
                additions=ceil((target-previous*retention**2)/(1+retention))
                yield {"setting":setting,"annual_retention_in_qualified_stock":retention,"year":year,"modeled_high_fitted_units":target,
                       "qualified_additions_or_refits_per_year_in_two_year_interval":additions,
                       "initial_new_installs_and_replacements_per_crew_year":(540 if setting=="residence" else 240)
                       if setting!="vehicle" else "",
                       "independent_building_or_hangar_crews_if_all_field_work":ceil(additions/(540 if setting=="residence" else 240))
                       if setting!="vehicle" else ""}
                previous=target


def vehicle_turnover(plans):
    stock=next(r["fitted_units"] for r in plans if r["case"]=="series_high" and r["setting"]=="vehicle")
    for annual in (16_200_000,20_000_000,26_000_000):
        for factory_share in (.60,.85,1.0):
            lifespan=sum(.985**years for years in range(8))
            factory=round(annual*factory_share*lifespan)
            gap=max(0,stock-factory)
            yield {"annual_new_vehicle_market":annual,"qualified_factory_share_each_year_2029_2036":factory_share,
                   "fitted_factory_vehicles_surviving_2036":factory,"fitted_high_vehicles":stock,
                   "existing_vehicle_retrofit_or_extra_supply_gap":gap,
                   "average_retained_additions_per_calendar_year_across_eight_years":ceil(gap/8),
                   "earliest_factory_install_year":2029}


def first_outcome_chain():
    for name,inputs in (
        ("source_illustrative",(.970,.995,.970,.980)),
        ("source_high_reliability",(.995,.999,.995,.996)),
        ("storm_interlock_and_clearance_pressure",(.94,.996,.95,.982)),
    ):
        intent,permission,travel,deadline=inputs
        yield {"case":name,"operable_and_recognized_intent":intent,"correct_local_scope_given_intent":permission,
               "measured_traversable_opening_given_scope":travel,"on_time_given_safe_travel":deadline,
               "joint_original_success":round(prod(inputs),9)}


def fleet_negatives():
    for daily in (12,40,100):
        for rate in (.001,.0001,1-.95**(1/(daily*30))):
            yield {"independent_negative_approaches_per_door_day":daily,"per_original_unintended_open_risk":round(rate,11),
                   "one_or_more_in_30_days_if_independent":round(1-(1-rate)**(daily*30),8),
                   "independent_zero_error_observations_to_bound_at_95_percent":ceil(log(.05)/log(1-rate))}


def sampling_near_cutoffs():
    z=NormalDist().inv_cdf(.95)
    for floor,observed in ((.90,.905),(.90,.91),(.90,.93),(.25,.26),(.25,.28),(.25,.32)):
        for effect in (1.5,2.2,3.2):
            n=ceil(effect*z*z*observed*(1-observed)/(observed-floor)**2)
            yield {"threshold":floor,"observed":observed,"design_effect":effect,
                   "usable_originals_before_nonresponse":n,"target_at_75_percent_follow_through":ceil(n/.75)}


def weighted(groups):
    total,proven,unknown=map(sum,zip(*groups))
    return proven/total,(proven+unknown)/total


def population(plans):
    by_case=defaultdict(dict)
    margin,verdict,examples=[],[],[]
    for a in plans:
        by_case[a["case"]][a["setting"]]=a["verified_approach_share"]
    by_case.update({
        "near_90_in_each_setting":dict.fromkeys(SETTINGS,.910),
        "residence_is_only_shortfall":dict(zip(SETTINGS,(.87,.94,.95,.94,.96))),
        "transport_lags_buildings":dict(zip(SETTINGS,(.94,.94,.95,.24,.83))),
        "insufficient_independent_fallback_audit":dict.fromkeys(SETTINGS,.95),
    })
    for scenario,rates in by_case.items():
        channel={}
        for setting,p in rates.items():
            rng=Random(456166+SETTINGS.index(setting))
            visits=[]
            for i in range(144):
                door_weight=rng.uniform(.5,1.5)
                tenancy=rng.uniform(-.047,.047)
                stats=[0.,0.,0.]
                for event in range(42):
                    weight=door_weight*rng.uniform(.82,1.18)
                    p_missing=.085 if scenario=="insufficient_independent_fallback_audit" and setting=="residence" else .011
                    verified=rng.random()>p_missing
                    originally_passes=rng.random()<min(1,max(0,p+tenancy))
                    durable=verified and originally_passes
                    stats[0]+=weight
                    stats[1]+=weight*durable
                    stats[2]+=weight*(not verified)
                    if i in (0,24) and event<18:
                        examples.append({"case":scenario,"setting":setting,"scope_cluster":i,
                                         "original_approach_id":f"{setting}-{i}-{event}","original_weight":round(weight,8),
                                         "lawful_foreground_approach":True,"independently_auditable_outcome":verified,
                                         "verified_actual_automatic_passage_with_fallback":durable if verified else ""})
                visits.append(stats)
            samples=[weighted(rng.choices(visits,k=len(visits))) for _ in range(499)]
            lo=sorted(a for a,_ in samples)[24]
            hi=sorted(b for _,b in samples)[474]
            center,possible=weighted(visits)
            for cut in (.25,.90):
                state="passes" if lo>=cut else "below" if hi<cut else "unresolved"
                channel[setting,cut]=state
                margin.append({"case":scenario,"setting":setting,"threshold":cut,"original_site_clusters":len(visits),
                               "original_encounters":len(visits)*42,"verified_point":round(center,8),
                               "unresolved_share":round(possible-center,8),"one_sided_95_proven_lower":round(lo,8),
                               "one_sided_95_possible_upper":round(hi,8),"state":state})
        def gate(scopes,threshold):
            states={channel[s,threshold] for s in scopes}
            return "passes" if states=={"passes"} else "below" if "below" in states else "unresolved"
        verdict.append({"case":scenario,"buildings_25":gate(SETTINGS[:3],.25),"buildings_90":gate(SETTINGS[:3],.90),
                        "buildings_and_vehicle_25":gate(SETTINGS[:4],.25),"five_settings_90":gate(SETTINGS,.90)})
    return {"weighted_population_bounds":margin,"national_gate_replay":verdict,"population_original_examples":examples}
