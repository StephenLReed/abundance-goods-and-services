"""Transparent planning sensitivities for household clustering and communications dependencies."""

from itertools import product
from math import ceil, log


def zero_false_warning_size():
    for observed_days, design_effect in product((300, 450, 600, 900, 1200), (1, 1.25, 1.5, 2, 3)):
        n_eff = observed_days/design_effect
        one_sided_upper = 1-.05**(1/n_eff)
        required = ceil(log(.05)/log(.99)*design_effect)
        yield dict(original_negative_person_days=observed_days,assumed_design_effect=design_effect,
                   illustrative_effective_days=n_eff,zero_false_one_sided_95_upper=round(one_sided_upper,7),
                   days_for_zero_false_one_percent=required,illustrative_upper_within_one_percent=one_sided_upper<=.01)


def referral_reliability():
    for local, carrier, dispatch, shared_failure in product((.95,.975,.99),(.70,.85,.95,.99),(.93,.97,.995),(0,.025,.075)):
        assumed_conditional = carrier*dispatch*(1-shared_failure)
        end_to_end = local*assumed_conditional
        yield dict(assumed_local_detection=local,carrier_without_shared_failure=carrier,
                   receiver_acknowledgment_given_carrier=dispatch,common_failure_exposure=shared_failure,
                   referral_ack_within_clock_given_qualified_trigger=round(assumed_conditional,6),
                   full_chain_from_original_positive=round(end_to_end,6),
                   illustrative_referral_floor_passes=assumed_conditional>=.9)
