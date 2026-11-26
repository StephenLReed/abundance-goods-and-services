"""Synthetic inert-marker evidence for E-015 cleaning of a vacated fixture."""

from dataclasses import dataclass, field, replace


BOWL_AND_WAND = ("bowl","wand exterior","wand moving contact")
RESIDENTIAL_FULL = (*BOWL_AND_WAND,"rim","seat top","seat underside")
EXTERIOR_BOUNDARIES = ("floor","flush control","door control","originally clean seat area")


@dataclass(frozen=True)
class Region:
    applied_marker: float = 100
    remaining_marker: float = 2
    residue_square_cm: float = .4
    independently_calibrated: bool = True

    def passes(self):
        return (self.independently_calibrated and self.applied_marker>0 and 0<=self.remaining_marker<=.05*self.applied_marker
                and 0<=self.residue_square_cm<=1)


@dataclass(frozen=True)
class Transfer:
    fraction_original_reference: float = .0003
    blank_fraction: float = .00001
    measurement_sd_fraction: float = .0001
    approved_transfer_upper_fraction: float = .001
    observed_visible_deposit: bool = False

    def distinguishable(self):
        cap=min(.001,self.approved_transfer_upper_fraction)
        return self.blank_fraction>=0 and self.measurement_sd_fraction>=0 and self.blank_fraction+3*self.measurement_sd_fraction<cap

    def passes(self):
        cap=min(.001,self.approved_transfer_upper_fraction)
        return (not self.observed_visible_deposit and 0<=self.fraction_original_reference<=cap
                and self.distinguishable())


@dataclass(frozen=True)
class Cycle:
    case: str
    original_used_and_unloaded: bool = True
    initial_independently_verified_unload_s: float = 0
    later_flush_s: float = 22
    actual_ready_s: float | None = 103
    automatic_after_unload_without_manual_cleaning: bool = True
    wand_installed_and_supported: bool = True
    fresh_safe_occupancy_cutoff_test: bool = True
    correctly_interrupted_on_original_early_reentry: bool = False
    pooled_liquid_at_next_contact: bool = False
    original_contact_transfer_at_readiness_g: float = .07
    regions: dict[str,Region] = field(default_factory=lambda:{x:Region() for x in RESIDENTIAL_FULL})
    exterior: dict[str,Transfer] = field(default_factory=lambda:{x:Transfer() for x in EXTERIOR_BOUNDARIES})


def assess(x):
    readout_time=x.actual_ready_s-x.initial_independently_verified_unload_s if x.actual_ready_s is not None else None
    timed=(x.original_used_and_unloaded and readout_time is not None and 0<=readout_time<=120
           and not x.correctly_interrupted_on_original_early_reentry)
    transfer=all(k in x.exterior and x.exterior[k].passes() for k in EXTERIOR_BOUNDARIES)
    detectable=all(k in x.exterior and x.exterior[k].distinguishable() for k in EXTERIOR_BOUNDARIES)
    contact=(not x.pooled_liquid_at_next_contact and 0<=x.original_contact_transfer_at_readiness_g<=.10)
    scoped=x.wand_installed_and_supported and timed and x.fresh_safe_occupancy_cutoff_test and transfer
    bowl=scoped and all(k in x.regions and x.regions[k].passes() for k in BOWL_AND_WAND)
    full=bowl and contact and all(k in x.regions and x.regions[k].passes() for k in RESIDENTIAL_FULL)
    return {"case":x.case,"eligible_original_departure":x.original_used_and_unloaded,
            "seconds_since_original_independent_unload":readout_time,
            "later_flush_seconds_since_first_unload":x.later_flush_s-x.initial_independently_verified_unload_s,
            "timely_readiness_from_original_departure":timed,"automatic_without_manual_cleaning":x.automatic_after_unload_without_manual_cleaning,
            "transfer_evidence_sensitive_enough_in_all_prespecified_locations":detectable,
            "original_exterior_transfer_and_detection_limit_pass":transfer,
            "verified_safe_interlock_in_controlled_test":x.fresh_safe_occupancy_cutoff_test,
            "clean_and_dry_skin_contact":contact,"bowl_and_wand_automatic_scope":bowl and x.automatic_after_unload_without_manual_cleaning,
            "full_fixture_automatic_verified_scope":full and x.automatic_after_unload_without_manual_cleaning,
            "full_physical_scope_with_manual_intervention_for_comparator":full and not x.automatic_after_unload_without_manual_cleaning}


def examples():
    x=Cycle("all_original_regions_qualified")
    for v in (
        x,
        replace(x,case="later_flush_does_not_restart_clock",later_flush_s=48,actual_ready_s=144),
        replace(x,case="safe_interruption_fails_timely_readiness",correctly_interrupted_on_original_early_reentry=True),
        replace(x,case="dry_internal_surfaces_but_exterior_floor_transfer",exterior={**x.exterior,"floor":Transfer(.0012)}),
        replace(x,case="floor_result_below_ceiling_but_measurement_too_noisy",exterior={**x.exterior,"floor":Transfer(.0005,.0002,.0003)}),
        replace(x,case="underside_missing_original_optical_record",regions={k:v for k,v in x.regions.items() if k!="seat underside"}),
        replace(x,case="entire_fixture_still_left_wet",original_contact_transfer_at_readiness_g=.14),
        replace(x,case="wand_free_model_not_in_principal_two_scores",wand_installed_and_supported=False),
        replace(x,case="short_manual_outside_cleaning_may_match_when_separately_scored",automatic_after_unload_without_manual_cleaning=False),
        replace(x,case="under_120_seconds_but_occupied_start_is_unsafe",fresh_safe_occupancy_cutoff_test=False),
    ):
        yield assess(v)
