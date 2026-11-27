"""Conditional single-opportunity model with early-state and deadline dependence."""

from itertools import product


def stage_transfer():
    for early_stage,sensitivity,false_early,deadline_if_stage,deadline_else,window in product(
            (.35,.5,.65),(.65,.78,.90),(.10,.18,.30),(.35,.55,.75),(.35,.55,.75),(10,20,30)):
        early=early_stage*sensitivity+(1-early_stage)*false_early
        deadline=early_stage*deadline_if_stage+(1-early_stage)*deadline_else
        exact=early_stage*sensitivity+early_stage*(1-sensitivity)*deadline_if_stage+(1-early_stage)*(1-false_early)*deadline_else
        matched=early*early_stage+(1-early)*deadline
        yield dict(early_target_probability=early_stage,early_sensitivity=sensitivity,early_false_trigger=false_early,
                   deadline_target_given_early_stage=deadline_if_stage,deadline_target_given_other=deadline_else,
                   candidate_early_minutes=window,real_cue_probability=round(exact,8),matched_cue_probability=round(matched,8),
                   real_minus_matched=round(exact-matched,8),expected_move_earlier=round(window*early,8))


def patch_cost():
    for patch_wave,materials,channel,devices,expected_retention in product((4,12,24,52),(1.5,3.2,5.8),(.12,.24),(18,41,65),(.55,.72,.85)):
        yield dict(annual_new_adhesive_and_sensor_kits=patch_wave,delivered_per_set=materials,
                   first_year_hub_and_reference_integration_cost=devices,annual_account_revenue=236,
                   channel_share=channel,expected_second_annual_retained_share=expected_retention,
                   annual_physical_cash=round(patch_wave*materials,2),first_year_remaining_after_physical_and_channel=round(236*(1-channel)-devices-patch_wave*materials,2))
