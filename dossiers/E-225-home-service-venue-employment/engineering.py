"""Distinguish relocated paid work from actual elimination of paid work."""

from itertools import product


def mixes():
    for demand,relocation,labor_kept,venue_overhead,all_new in product(
            (.9,1,1.1,1.25),(.15,.25,.50,.75,.9),(0,.25,.50,.80,1),(0,.025,.05,.10),(0,.02,.07)):
        venue=demand*(1-relocation)+venue_overhead
        all_human=demand*(1-relocation+labor_kept*relocation)+venue_overhead+all_new
        yield dict(original_service_volume_index=demand,matched_share_moved_away=relocation,
                   displaced_tasks_retain_paid_labor_fraction=labor_kept,new_venue_oversight_as_baseline_fraction=venue_overhead,
                   new_nonvenue_paid_oversight_as_baseline_fraction=all_new,
                   venue_hours_index=round(venue,6),all_human_hours_index=round(all_human,6),
                   venue_25_percent_loss=round(venue,6)<=.75,human_25_percent_loss=round(all_human,6)<=.75)


def study_cost():
    for venues,effort,loaded,retained in product((200,500,1200,2800),(2,6,10),(68,110,160),(.75,.85,.95)):
        expenses=venues*effort*loaded
        yield dict(original_venues=venues,staff_hours_per_original_venue=effort,assumed_loaded_cost=loaded,
                   matched_two_year_retention=retained,expected_matched_venues=round(venues*retained),
                   direct_baseline_and_delivery_cost=expenses,direct_cost_per_original_expected_match=round(expenses/(venues*retained),2))
