"""Operating-power and heat-delivery arithmetic on the original hour."""

from math import ceil


def power():
    for watts,duty,aux in ((14,.40,.7),(25,.50,.7),(32,.62,.8),(42,.56,1.1)):
        for runtime in (3,5,7):
            active_w=watts*duty+aux
            active_kwh=active_w*runtime*220/1000
            for attrition in (0,.17):
                battery_wh=86*.80*(1-attrition)
                yield {"rated_element_watts":watts,"original_active_schedule_duty":duty,"auxiliary_input_watts":aux,
                       "use_hours_per_day":runtime,"ordinary_usage_days":220,"battery_capacity_loss_sensitivity":attrition,
                       "mean_total_electric_watts_during_use":round(active_w,4),
                       "maximum_mean_direct_element_watts_before_losses":round(watts*duty,4),
                       "annual_active_electricity_kwh":round(active_kwh,5),
                       "annual_active_electricity_cost_at_18c":round(active_kwh*.18,3),
                       "illustrative_battery_usable_wh":round(battery_wh,4),"provided_hours_under_battery_assumptions":round(battery_wh/active_w,4)}


def early_cutoff():
    for initial in (15,24,34):
        for active in (15,30,45,60):
            for useful_fraction in (.55,.7,1.):
                yield {"device_rated_element_w":initial,"active_minutes_of_assigned_sixty":active,
                       "illustrative_mean_fraction_of_element_power_with_actual_whole_occupant_benefit":useful_fraction,
                       "full_hour_mean_direct_delivery_ceiling_at_chosen_loss_fraction":round(initial*(active/60)*useful_fraction,4),
                       "minimum_active_minutes_for_twelve_watt_mean_at_that_loss_fraction":
                       ceil(12*60/(initial*useful_fraction))}


def matched_owned_cost():
    for modality,base,premium,service,energy_kwh in (
        ("integrated_heating",510,0,27,14.52),
        ("independent_heat_controls",645,0,36,14.52),
        ("heated_and_ventilated_with_storage",795,0,47,14.52+16.676),
        ("heated_true_chilled_air",1250,0,65,14.52+62.7),
        ("removable_matched_both_zones_existing_seat",0,134,14,14.52),
        ("removable_matched_both_zones_new_seat",320,134,14,14.52),
        ("incremental_powered_fit_add_on_example",0,200,18,14.52),
    ):
        for years in (7,8):
            d=.05
            money=(base+premium)*d/(1-(1+d)**-years)+service
            yield {"product":modality,"basis_2026_dollars":base+premium,"included_annual_service":service,
                   "assumed_years":years,"annual_real_discount_rate":d,"energy_kwh":round(energy_kwh,4),
                   "annualized_energy_and_ownership_equivalent":round(money+energy_kwh*.18,3)}


def fixtures():
    return {"use_and_battery_power":list(power()),"timer_and_full_hour_heat_sensitivity":list(early_cutoff()),
            "mode_owner_cost":list(matched_owned_cost())}
