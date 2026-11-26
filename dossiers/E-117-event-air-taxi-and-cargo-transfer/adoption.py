"""Preserve the source estimate and size a separate canon-level event market."""

from math import ceil

APPROVED = (
    ("slow",57.44,22.66,9.14,1.752,.167,1.181,.714,2.846,.141,.939,6.65,83.84,7.76,2.05,5.90,1.40),
    ("central",69.02,40.05,26.11,8.611,1.386,6.064,3.850,10.446,.872,4.397,15.75,69.45,6.18,11.03,21.77,6.01),
    ("rapid",82.49,66.08,60.87,33.759,10.210,24.776,16.418,34.631,5.721,16.700,24.40,38.49,3.35,46.73,59.75,20.39),
)


def forecast():
    fields = ("track request_preparation sites_and_fleet two_passenger_events linked_air_cargo linked_no_pilot_any_guests "
              "linked_100_legs linked_90_min linked_180_min linked_no_pilot_dependence_lower linked_no_pilot_dependence_upper "
              "ordered_air_guests_surface_cargo ordered_surface_both unresolved ordering_share_among_linked_and_surface "
              "linked_given_early_broad_ai linked_otherwise").split()
    yield from (dict(zip(fields,r,strict=True)) for r in APPROVED)


def access():
    for case, broad_air, guests, linked, no_pilot, available, surface in (
        ("base",120,0,0,0,0,950),("central",320,1,0,0,1,2750),
        ("central_conditional_on_normal_linked_cargo_release",320,3,2,0,1,2750),
        ("series_high",680,48,48,48,16,8200),
    ):
        yield {
            "case":case,"premium_event_air_transfer_offers_across_all_scopes":broad_air,
            "events_with_exact_guest_arrival_threshold":guests,"linked_original_guest_and_uncrewed_cargo_events":linked,
            "fully_pilotless_linked_events":no_pilot,"dedicated_eligible_venues":available,
            "other_surface_first_matched_packages":surface,
        }


def series_backcast(e113,e114,e115):
    for year, venues, qualifying, regions, new_dedicated, shared in (
        (2030,0,0,0,0,0),(2031,0,0,0,0,0),(2032,1,2,1,70,7),
        (2033,3,7,1,77,0),(2034,6,16,2,143,11),(2035,11,30,3,218,13),(2036,16,48,4,280,28),
    ):
        e113_fleet = int(e113[year]["end_us_pilotless_tails"])
        prior_long_short_allocation = int(e114[year]["allocated_short_tails"])
        prior_roofs = int(e115[year]["e113_tails_eligible_for_exclusive_timed_roof_shift"])
        residual = e113_fleet-prior_long_short_allocation-prior_roofs
        assert residual>=shared
        assert regions*77==new_dedicated+shared
        yield {
            "year":year,"approved_venue_terminal_pairs":venues,
            "linked_completed_events_upper_target":qualifying,
            "minimum_dates_to_underwrite_at_81_percent_independent_completion":ceil(qualifying/.81),"regional_parallelizable_fleet_pools":regions,
            "additional_event_duty_aircraft_with_exclusive_lease_or_purchase":new_dedicated,
            "transferable_e113_tails_with_independently_verified_nonoverlapping_hours":shared,
            "existing_e113_tail_equivalents_left_after_e114_and_e115":residual,
            "unique_assigned_event_aircraft":new_dedicated+shared,"ready_targets_per_simultaneous_event":56,
            "expected_inbound_guest_legs_at_100_per_event":qualifying*100,
            "minimum_total_guests":qualifying*400,"separate_11_load_cargo_legs":qualifying*11,
            "delivered_minimum_cargo_kg_at_scope_gate":qualifying*1000,
        }
