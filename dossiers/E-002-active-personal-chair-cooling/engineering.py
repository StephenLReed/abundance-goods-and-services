"""Engineering sensitivities for cooling load, electricity and latent reset."""

from math import exp, log


def saturation_kpa(c):
    return .61094*exp(17.625*c/(c+243.04))


def vapor_kpa(c,relative_humidity):
    return saturation_kpa(c)*relative_humidity/100


def dewpoint(c,rh):
    log_ratio=log(vapor_kpa(c,rh)/.61094)
    return 243.04*log_ratio/(17.625-log_ratio)


def air_loads():
    pressure=101.325
    for temp,rh in ((28,45),(28,60),(30,60),(32,70)):
        incoming=vapor_kpa(temp,rh)
        incoming_mass=.62198*incoming/(pressure-incoming)
        density=(pressure-incoming)*1000/(287.05*(temp+273.15))
        for flow in (3,5,10):
            for dest in (temp-2,temp-3,temp-6,18):
                moisture_out=min(incoming,saturation_kpa(dest))
                out_mass=.62198*moisture_out/(pressure-moisture_out)
                m=density*flow/1000
                sensible=m*(1006+1860*incoming_mass)*(temp-dest)
                latent=m*2450000*max(0,incoming_mass-out_mass)
                yield {"room_c":temp,"room_rh_percent":rh,"background_dewpoint_c":round(dewpoint(temp,rh),3),
                       "loaded_delivery_l_s":flow,"delivery_target_c":dest,"dry_air_mass_flow_kg_s":round(m,7),
                       "estimated_air_path_sensible_w":round(sensible,3),"estimated_air_path_latent_w":round(latent,3),
                       "air_conditioning_thermal_load_w":round(sensible+latent,3),
                       "estimated_condensate_grams_per_hour":round(3600000*m*(incoming_mass-out_mass),3)}


def heat_balance():
    for cold in (30,72,225):
        for cop in (.45,.80,1.70,2.5):
            for aux in (5,10):
                electric=cold/cop+aux
                annual=electric*6*220/1000
                extra_hvac=annual/3.0
                yield {"isolated_cold_side_w":cold,"heat_pump_cop_excluding_aux":cop,"internal_aux_w":aux,
                       "total_input_w":round(electric,4),"indoor_hot_side_gross_w":round(cold+electric,4),
                       "approximate_steady_net_indoor_heat_w":round(electric,4),"electric_kwh_at_1320_hours":round(annual,4),
                       "electric_cost_at_18c":round(annual*.18,4),
                       "extra_room_hvac_kwh_if_all_heat_removed_at_room_cop_3":round(extra_hvac,4)}


def storage():
    for mass in (.48,.85,1.2):
        for usable in (.55,.78,1.0):
            for load in (12,20,32):
                capacity_wh=mass*180/3.6*usable
                reset_wh=capacity_wh/.85+8
                yield {"pcm_kg":mass,"latent_nameplate_kj_per_kg":180,"verified_usable_fraction_assumed":usable,
                       "incremental_load_w":load,"usable_store_capacity_wh":round(capacity_wh,4),
                       "minutes_until_buffer_exhausted_at_steady_load":round(60*capacity_wh/load,4),
                       "hypothetical_reset_input_wh_including_aux":round(reset_wh,4),
                       "fan_input_wh_for_six_hours_at_4_8_w":28.8,
                       "one_sustained_original_hour_possible_on_capacity_alone":capacity_wh>=load,
                       "annual_store_reset_cost_at_220_uses_and_18c":round(reset_wh*.220*.18,4)}


def fixtures():
    return {"loaded_air_and_condensate":list(air_loads()),"thermal_power_and_room_load":list(heat_balance()),
            "finite_store_capacity_and_reset":list(storage())}
