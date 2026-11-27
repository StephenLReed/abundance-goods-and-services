"""Bound archive availability, format retention and cost for the restoration program."""

from itertools import product


def retrieval():
    for artifacts,recover,independent,witnesses,precision in product(
            (3,8,15,30),(.58,.78,.90,.988),(.82,.93,.99),(1,2,3),(.87,.94,.985)):
        # Multiple custodial routes can help only within the chosen common availability stratum.
        all_artifact_probability=(1-(1-recover)**witnesses)*independent
        yield dict(original_artifact_count=artifacts,hypothetical_per_copy_recoverability=recover,
                   independent_custodial_routes=witnesses,common_format_and_rights_retention=independent,
                   observed_artifact_yield_assumption=round(all_artifact_probability,6),
                   all_original_artifacts_survive_toy=round(all_artifact_probability**artifacts,6),
                   retained_and_correct_attributable_item_probability=round(all_artifact_probability*precision,6))


def audit_effort():
    for candidates,num_media,media_hours,records_hours,recovery,wage in product(
            (10,25,80,240),(2,5,11),(.4,2,6),(2,5,10),(12,40,150),(78,125,190)):
        hours=candidates*(num_media*media_hours+records_hours+recovery)
        yield dict(candidate_archives=candidates,input_media_classes_or_batches=num_media,processing_staff_hours_each=media_hours,
                   permissions_and_custody_hours=records_hours,extra_restore_and_independent_review_hours=recovery,
                   population_direct_staff_hours=round(hours,4),direct_review_cost_2026_usd=round(hours*wage,2),
                   secure_storage_and_external_rights_not_priced_here=True)
