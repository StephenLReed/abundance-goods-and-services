"""Replay event overlap, pessimistic actual-player coverage and independent audience exposure."""

from itertools import product


def overlap():
    for coach,calls,shared_interruption,n in product((.22,.42,.60,.78),(.27,.48,.65,.75),(0,.04,.12),(100,200,500)):
        minimum=max(0,coach+calls-1)
        maximum=min(coach,calls)
        independent=coach*calls*(1-shared_interruption)
        yield dict(original_fixtures=n,observed_coaching_marginal=coach,observed_officiating_marginal=calls,
                   exact_overlap_lower_fixtures=round(n*minimum),exact_overlap_upper_fixtures=round(n*maximum),
                   separate_shared_interruption_assumption=shared_interruption,illustrative_planned_joint=round(independent,6),
                   meets_twenty_percent_conditionally=independent>=.2,meets_fifty_percent_conditionally=independent>=.5)


def player_exposure():
    for base, cancel, unknown, machine in product((10000,100000),(.03,.12,.26),(.001,.004,.008), (0,.002,.014,.051)):
        played=base*(1-cancel)
        human=played*(1-unknown-machine)
        yield dict(frozen_scheduled_baseline=base,original_cancelled_fraction=cancel,unresolved_played_fraction=unknown,
                   machine_played_share=machine,estimated_observed=round(played),verified_human_lower=round(human/played,6),
                   amount_continues=round(played/base,6),human_point_requirements=played>=.75*base and human>=.995*played)


def audiences():
    for admissions,viewer_hours,other_hours,retention in product(
        (750,1800,6500),(4500,10000,500000),(5_000_000,50_000_000,140_000_000),(.38,.5,.65)
    ):
        yield dict(paid_robot_admissions=admissions,us_viewer_hours=viewer_hours,human_comparison_viewer_hours=other_hours,
                   share_in_joint_viewer_frame=round(viewer_hours/(viewer_hours+other_hours),7),
                   autonomous_team_return_share=retention,
                   admission_or_stream_and_return_assumptions_met=(admissions>=1000 or viewer_hours>=10000) and retention>=.5)
