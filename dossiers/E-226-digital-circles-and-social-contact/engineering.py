"""Screen live-contact supply, weak-tie recovery and clustered study size."""

from itertools import product


def contact_supply():
    for loss,weak_loss,engagement,delivery,completion,incrementality,weak_share in product(
            (.7,1.2,1.8),(.45,.8,1.2),(.40,.65,.80),(.73,.90,.96),(.36,.55,.68),(.61,.82,.9),(.30,.40,.65)):
        if weak_loss>loss:
            continue
        per_offered=engagement*delivery*completion*incrementality
        all_required=.75*loss
        weak_required=.5*weak_loss
        opportunities=all_required/per_offered
        yield dict(original_net_loss_per_adult_week=loss,original_weak_tie_loss_per_adult_week=weak_loss,
                   engagement=engagement,delivered_given_opportunity=delivery,
                   completed_given_delivery=completion,incremental_given_completion=incrementality,
                   weak_tie_fraction_of_increment=weak_share,
                   min_opportunities_per_participating_adult_week=round(opportunities,6),
                   meets_weak_ties_at_all_contact_boundary=weak_share>=.4 and all_required*weak_share>=weak_required,
                   opportunities_required_to_meet_both_at_assumed_weak_share=round(max(opportunities,weak_required/(per_offered*weak_share)),6)
                   if weak_share>=.4 else None)


def group_sizes():
    for catchments,arms,clusters,participants,icc,response in product(
            (2,3),(2,),(20,25,40,60),(40,85,125,150),(0,.018,.05,.10),(.72,.85,.94)):
        total=catchments*arms*clusters*participants
        adj=1+(participants-1)*icc
        yield dict(study_catchments=catchments,arms=arms,original_clusters_per_arm_per_catchment=clusters,
                   originally_assigned_adults=total,assumed_response=response,intracluster_correlation=icc,
                   approximate_participants_effective_after_followup=round(total*response/adj),
                   descriptive_cluster_design_effect=round(adj,6),assigned_denominator_floor=total>=10000,
                   explicitly_requires_full_prospective_power_and_spillover_study=True)
