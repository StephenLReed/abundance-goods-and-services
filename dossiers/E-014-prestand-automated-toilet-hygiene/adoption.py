"""Replays approved milestones and models installation, retained use and access."""

from collections import namedtuple
from math import ceil, floor


House = namedtuple("House", "tech paid adaptive access reach manual")
CASES = {
    "restricted":(.28,House(.78,.73,.43,.37,.20,.77),House(.90,.83,.57,.56,.37,.86)),
    "central":(.61,House(.90,.82,.56,.51,.34,.86),House(.985,.94,.78,.72,.61,.96)),
    "fast_manufacturing":(.81,House(.96,.90,.71,.65,.48,.92),House(.998,.984,.92,.90,.80,.98)),
}


def states(s):
    main=s.tech*s.paid
    return s.tech,main,main*s.adaptive,main*s.access,main*s.reach,(1-main)*s.manual


def forecast():
    scopes=("technical","same_paid_one_request","same_fixture_adaptive","additional_access_cohort","national_one_percent","ordered_staged_alternative")
    for name,(w,lower,higher) in CASES.items():
        merged=[(1-w)*a+w*b for a,b in zip(states(lower),states(higher),strict=True)]
        yield {"case":name,**dict(zip(scopes,merged,strict=True)),
               "one_request_share_of_ordered_pair":merged[1]/(merged[1]+merged[-1])}


HOUSEHOLDS=144_755_301
CASE_ASSUMPTIONS = {
    "base":(((.58,.94,.022,.83),(.42,.59,.019,.82)),.32,10_500_000,.06),
    "central":(((.74,.96,.133,.875),(.57,.68,.086,.845)),.61,10_500_000,.22),
    "series_high":(((.95,.99,.928,.905),(.92,.94,.92,.884)),.83,10_500_000,.78),
}


def adoption():
    result=[]
    by_tenure=[]
    owners=round(.65*HOUSEHOLDS)
    for label,(slots,adaptive_rate,access_frame,additional_access_share) in CASE_ASSUMPTIONS.items():
        total=installed=0
        for tenure,n,(suitable,permission,buy,recurrence) in zip(("own","rent"),(owners,HOUSEHOLDS-owners),slots,strict=True):
            compatible=round(n*suitable*permission)
            deployed=round(compatible*buy)
            active=round(deployed*recurrence)
            installed+=deployed
            total+=active
            by_tenure.append({"case":label,"tenure":tenure,"occupied_us_home_frame":n,
                             "installed_plumbing_power_and_fixture_eligibility":suitable,"approved_property_or_occupant_permission":permission,
                             "buy_or_funded_install_uptake":buy,"repeat_qualifying_use_given_install":recurrence,
                             "independently_eligible_and_permitted_homes":compatible,"properly_installed_homes":deployed,
                             "qualified_ordinary_recurrent_homes":active})
        adaptive=round(total*adaptive_rate)
        additional=min(total,round(access_frame*additional_access_share))
        result.append({"case":label,"original_us_occupied_homes":HOUSEHOLDS,"qualified_primary_one_request_recurrent_homes":total,
                       "share_of_occupied_homes":total/HOUSEHOLDS,"eligible_installed_home_stock":installed,
                       "also_verified_adaptive_in_original_configuration":adaptive,"assumed_home_accessible_scope_population":access_frame,
                       "additional_access_group_recurrent_homes_overlapping_primary":additional})
    return result,by_tenure


def high_roadmap(target):
    for keep in (.90,.95,.98):
        previous=0
        for year,fraction in ((2030,.075),(2032,.265),(2034,.60),(2036,1)):
            n=round(target*fraction)
            new=ceil((n-previous*keep*keep)/(1+keep))
            secondary=ceil(new*.135)
            fixture_units=new+secondary
            professional=ceil(.34*fixture_units)
            actual_available_after_yield=ceil(fixture_units/.976)
            # Rounded upper assumption from the recent annual privately owned U.S. completions.
            other_properties=max(0,new-1_500_000)
            yield {"annual_eligible_retention":keep,"year":year,"qualified_original_us_home_target":n,
                   "annual_first_or_renewed_homes_over_step":new,"annual_secondary_installs_outside_numerator":secondary,
                   "annual_required_new_or_proven_equivalent_units":fixture_units,"factory_starts_if_all_new_at_97_6pct_yield":actual_available_after_yield,
                   "approved_professional_training_or_site_visits_required":professional,
                   "safe_existing_supply_and_approved_self_or_kit":fixture_units-professional,
                   "minimum_units_in_existing_homes_even_if_all_new_builds_qualify":other_properties}
            previous=n


def installers(trajectory):
    max_y=next(s for s in trajectory if s["year"]==2036 and s["annual_eligible_retention"]==.95)
    jobs=max_y["annual_required_new_or_proven_equivalent_units"]
    for share in (.22,.34,.57):
        professional=ceil(jobs*share)
        for jobs_per_day,works,booked in ((2,210,.78),(4,220,.80),(6,230,.86)):
            capacity=floor(jobs_per_day*works*booked)
            yield {"total_annual_hardware_and_certified_installations":jobs,"share_that_requires_site_professional":share,
                   "professional_visits":professional,"assumed_completed_visits_per_fully_scheduled_day":jobs_per_day,
                   "annual_possible_field_days":works,"schedule_realization":booked,"completed_visits_per_crew_equivalent":capacity,
                   "additional_qualified_parallel_crew_equivalents":ceil(professional/capacity)}


def intervention_resources():
    for name,wash,drain,dry,flow,idle,eff in (
        ("fast_lower_flow",36,5,66,.32,1,.82),("near_deadline",40,4,75,.43,2,.84),
        ("reposition_or_slow_dry",50,7,82,.43,5,.84),
    ):
        liters=wash*flow/60
        useful=liters*4186*20/3600
        dryer=347*dry/3600
        for cycles in (1,2,4):
            yield {"cycle":name,"wash_s":wash,"drain_and_switch_s":drain,"dryer_s":dry,"elapsed_before_idle_s":wash+drain+dry,
                   "under_120_seconds_total":wash+drain+dry<=120,"measured_delivery_to_be_tested_l_per_min":flow,
                   "hypothetical_liters_new_water_in_cycle":liters,"useful_wh_for_twenty_degree_heating":useful,"assumed_heater_efficiency":eff,
                   "illustrative_dryer_heater_input_wh":dryer,"annual_use_cycles_per_home_day":cycles,
                   "annual_incremental_user_wash_water_liters":365*cycles*liters,
                   "modeled_annual_wh_plus_baseline_idle_before_motors":round(365*cycles*(useful/eff+dryer)+365*24*idle,3)}


def quality_sensitivities():
    for wash,dry in ((.97,.94),(.96,.89),(.98,.955),(.94,.95)):
        joint=wash*dry
        for n in (40,100,300,600):
            yield {"wash_completion_probability_assumed":wash,"conditional_dry_completion_probability_assumed":dry,
                   "joint_completion_before_further_failure":joint,"meets_90pct_point_if_other_terms_hold":joint>=.90,
                   "independent_registered_eligible_trials_with_zero_failures":n,
                   "exact_one_sided_95_zero_adverse_rate_upper":1-.05**(1/n)}


def funded_access():
    for case,upfront,ongoing,contact,offer_fraction in (
        ("consumer_access_vouchers",215,34,20,.70),("accessible_install_and_fitting",425,71,45,.79),
        ("enhanced_fitting_and_renewal",680,113,62,.72),
    ):
        previous=total=npv=0
        for year,active in enumerate((15_000,52_000,118_000,216_000,392_000,620_000,900_000,1_250_000,1_580_000,1_880_000),2028):
            active_new=ceil(active-previous*.94)
            eligible_offers=ceil(active_new/offer_fraction)
            cash=active_new*upfront+eligible_offers*contact+active*ongoing
            total+=cash
            npv+=cash/1.12**(year-2027)
            yield {"case":case,"year":year,"target_additional_distinct_active_homes":active,"first_or_renewed_successful_installations":active_new,
                   "offered_households_at_stated_conversion":eligible_offers,"assumed_conversion_from_offer":offer_fraction,
                   "independently_eligible_outreach_cash_per_offer":contact,"cash_per_successful_new_placement":upfront,
                   "annual_support_per_active_home":ongoing,"cash_outlay_2026_dollars":cash,"cumulative_real_cost":total,"npv_2027":round(npv)}
            previous=active
