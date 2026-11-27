"""Evaluate simultaneous opposite occupied thermal and support settings."""

from dataclasses import dataclass
from datetime import date, timedelta

CUTOFF=date(2036,12,31)


@dataclass(frozen=True)
class Challenge:
    original_order: int
    occupant_a_on_left: bool
    left_is_warm_and_soft: bool
    both_loaded_through_all_tests: bool
    same_predeclared_resting_baseline_and_independent_reference: bool
    duration_minute: int
    occupied_warming_w: float
    occupied_cooling_w: float
    simultaneous_left_stiffness_change: float
    simultaneous_right_stiffness_change: float
    neighboring_microclimate_upper_abs_c: float
    neighboring_stiffness_upper_relative: float
    cold_delivery_below_room_c: float
    verified_active_refrigeration: bool

    def passes(self):
        return (self.both_loaded_through_all_tests and self.same_predeclared_resting_baseline_and_independent_reference
                and self.duration_minute>=20 and self.occupied_warming_w>=10 and self.occupied_cooling_w>=10
                and min(self.simultaneous_left_stiffness_change,self.simultaneous_right_stiffness_change)>=.15
                and 0<=self.neighboring_microclimate_upper_abs_c<=.5
                and 0<=self.neighboring_stiffness_upper_relative<=.05)

    def cold(self):
        return self.passes() and self.verified_active_refrigeration and self.cold_delivery_below_room_c>=2


@dataclass(frozen=True)
class Home:
    identifier: str
    operator: str
    class_name: str
    route: str
    beginning: date
    ending: date
    paid_occupied_us_and_two_original_consenting_adults: bool
    independently_operated_offering_and_frozen_condition: bool
    physical_manual_and_power_loss_safety: bool
    independently_verified_surface_bound_all_claimed_conditions: bool
    cleaning_startup_moisture_and_noise_audited: bool
    original_challenges: tuple[Challenge,...]
    portable_recall_permission_cleanup_and_physical_match: bool = False

    def passes(self, branch):
        entries=self.original_challenges
        if not (self.paid_occupied_us_and_two_original_consenting_adults and self.ending<=CUTOFF
                and self.ending>=self.beginning+timedelta(days=89)
                and self.independently_operated_offering_and_frozen_condition and self.physical_manual_and_power_loss_safety
                and self.independently_verified_surface_bound_all_claimed_conditions and self.cleaning_startup_moisture_and_noise_audited
                and len(entries)>=20 and all(row.original_order==i for i,row in enumerate(entries,1))):
            return False
        successes=tuple(row for row in entries if (row.cold() if branch=="refrigerated" else row.passes()))
        modes={(row.occupant_a_on_left,row.left_is_warm_and_soft) for row in successes}
        good_swaps=sum(one.left_is_warm_and_soft!=two.left_is_warm_and_soft
                       for one,two in zip(successes,successes[1:]))
        return (len(successes)>=.9*len(entries) and len(modes)==4 and good_swaps>=8
                and (branch!="recall" or self.portable_recall_permission_cleanup_and_physical_match))


def evaluate(homes,class_name,route,branch="main"):
    original=homes[:20]
    providers={h.operator for h in original}
    return (len(original)==20 and len({h.identifier for h in original})==20 and len(providers)==2
            and all(sum(h.operator==operator for h in original)==10 for operator in providers)
            and all(h.class_name==class_name and h.route==route and h.passes(branch) for h in original))


@dataclass(frozen=True)
class NaturalUse:
    """One independently verified two-adult active session in the fixed block."""
    started: date
    two_actual_users_and_zones: bool


def natural_repeat(beginning,observations):
    verified={s.started for s in observations if s.two_actual_users_and_zones
              and 0<=(s.started-beginning).days<90}
    return len(verified)>=6 and len({(d-beginning).days//7 for d in verified})>=3


def national_reach(named_integrated_class_passes,lower_weighted_share,occupied_population_and_retired_audited,
                   natural_sessions_independently_checked):
    return (named_integrated_class_passes and occupied_population_and_retired_audited
            and natural_sessions_independently_checked and .01<=lower_weighted_share<=1)
