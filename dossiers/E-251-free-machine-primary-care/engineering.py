"""Workload and staffing sensitivities for delivered primary care and external referrals."""

from itertools import product
from math import ceil


def sizing():
    for covered_m, use, fee in product((16.5, 58, 264, 270.6, 313.5), (.5, 1, 2), (30, 65, 125)):
        n = round(covered_m*1_000_000*use)
        yield dict(practical_residents_m=covered_m, annual_episode_frequency=use, annual_episodes=n,
                   operating_day_episodes=ceil(n/250), per_episode_constant_2026_dollars=fee, estimated_annual_cost=n*fee)


def personnel():
    for n, machine, escalation, clinician_minutes in product((6e6, 50e6, 264e6), (.60, .72, .83), (.08,.14,.24), (13,25)):
        assessed = n*machine
        receiving = assessed*escalation
        # Receiving clinician capacity is budgeted and tested separately.
        core_h = ((n-assessed)*26 + assessed*5)/60
        receiving_h = receiving*clinician_minutes/60
        yield dict(original_requests=int(n), target_substantive_machine_share=machine,
                   machine_assessed=int(assessed), escalated_from_machine=int(receiving),
                   assumed_receiving_work_minutes=clinician_minutes, primary_fte=ceil(core_h/1450),
                   incremental_receiving_fte=ceil(receiving_h/1450))


def households():
    for total_m, no_citizen_frac, person_access, rate_within_household in product(
        (136, 142, 148), (.035,.055), (.72,.80,.88,.95), (0,.35,.65)
    ):
        shares = (.33, .35, .20, .12)
        sizes = (1, 2, 3, 4)
        all_access = sum(share*(rate_within_household*person_access +
                                (1-rate_within_household)*person_access**size)
                         for share, size in zip(shares, sizes))
        modeled = (1-no_citizen_frac)*all_access
        yield dict(occupied_households_m=total_m, no_citizen_share=no_citizen_frac,
                   assumed_individual_access=person_access, modeled_common_access_factor=rate_within_household,
                   all_eligible_members_with_access_share=round(modeled,5), qualifying_households_m=round(total_m*modeled,4),
                   point_household_majority_target=modeled>.5)
