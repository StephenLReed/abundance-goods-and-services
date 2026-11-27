"""Design sensitivities for rare events, binding authority and exposure-matched disputes."""

from itertools import product
from math import ceil, log


def few_observed_errors():
    for limit, design in product((.01,.005,.001),(1,1.35,1.6,2.1)):
        independent = ceil(log(.05)/log(1-limit))
        needed = ceil(independent*design)
        yield dict(target_upper_error=limit,variance_inflation_assumption=design,zero_error_independent_required=independent,
                   actual_original_exposure_plan=needed,one_sided_upper_at_planned=round(1-.05**(design/needed),8))


def rare_contact_class():
    for prevalence, sensitivity, false_positive in product((.001,.005,.01,.025),(.9,.95,.985),(.0005,.001,.004)):
        hits=100_000*prevalence*sensitivity
        wrong=100_000*(1-prevalence)*false_positive
        yield dict(original_opportunities=100000,ordinary_positive_prevalence=prevalence,sensitivity=sensitivity,
                   false_positive_rate=false_positive,true_calls=round(hits,4),false_calls=round(wrong,4),
                   prevalence_weighted_precision=round(hits/(hits+wrong),7),meets_both_ninety_percent=sensitivity>=.9 and hits>=9*wrong)


def authority_availability():
    for uptime, binding_on_live, loss in product((.90,.96,.99,.997),(.94,.97,.99,1),(0,.015,.04)):
        share=uptime*binding_on_live*(1-loss)
        yield dict(output_before_deadline=uptime,authorized_machine_outcomes_if_timely=binding_on_live,
                   additional_shared_scope_interruption=loss,original_joint_binding=round(share,7),
                   circuit_meets_95_percent=share>=.95,target_site_meets_90_percent=share>=.90)
