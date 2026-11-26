"""Score production-level quietness and separable FMVSS or special-authority gates."""

from collections import defaultdict
from dataclasses import dataclass, replace
from statistics import median

SPEEDS = (10, 20)
SIDES = ("left", "right")
STATIONARY = ("forward_ready", "reverse_selected")
PROBE_LOCATIONS = ("left", "right", "front", "rear")


@dataclass(frozen=True)
class ProductionConfig:
    configuration: str
    model_line: str
    ordinary_us_passenger_bev: bool
    verified_us_deliveries_2036: int
    independently_verified_pedestrian_sound_compliance: bool
    production_acoustic_hardware_tires_and_settings_match: bool
    default_exterior_entertainment_sound: bool
    stock_season_and_test_surface_declared: bool
    active_exterior_audio_source: bool
    dedicated_alert_or_intentional_synthesis: bool
    lawful_ordinary_specific_tire_only_scope: bool


@dataclass(frozen=True)
class PassBy:
    configuration: str
    original_run: str
    target_kph: int
    speed_kph: float
    side: str
    independent_calibration_and_dry_pavement_verified: bool
    distance_m: float
    height_m: float
    background_dba: float
    la_fast_maximum: float
    original_30_sec_pre_post_la_fast_background_recorded: bool


@dataclass(frozen=True)
class LiteralProbe:
    configuration: str
    position: str
    operating_state: str
    distance_m: float
    independent_calibration: bool
    background_dba: float
    repeated_30_dba_reference_detection_verified: bool
    confirmed_no_attributable_nontire_sound_at_limit: bool
    confirmed_source_separation_at_limit: bool


def run_valid(r):
    return (
        r.target_kph in SPEEDS and r.side in SIDES and abs(r.speed_kph-r.target_kph)<=1
        and r.independent_calibration_and_dry_pavement_verified and r.distance_m==7.5 and r.height_m==1.2
        and r.original_30_sec_pre_post_la_fast_background_recorded and r.background_dba<=40
    )


def inspect(config, runs, probes):
    normal = (
        config.ordinary_us_passenger_bev and config.independently_verified_pedestrian_sound_compliance
        and not config.default_exterior_entertainment_sound and config.production_acoustic_hardware_tires_and_settings_match
        and config.stock_season_and_test_surface_declared
    )
    valid = defaultdict(list)
    for r in runs:
        if run_valid(r):
            valid[r.target_kph,r.side].append(r.la_fast_maximum)
    ordered = [valid[speed,side] for speed in SPEEDS for side in SIDES]
    identified = all(len(values)>=3 for values in ordered)
    quiet = normal and identified and all(median(values)<=55 for values in ordered)
    strict = quiet and all(max(values)<=55 for values in ordered)
    natural = quiet and not config.dedicated_alert_or_intentional_synthesis and not config.active_exterior_audio_source
    separation = {
        (p.operating_state,p.position) for p in probes
        if p.distance_m==2 and p.independent_calibration and p.confirmed_source_separation_at_limit
        and p.confirmed_no_attributable_nontire_sound_at_limit and p.repeated_30_dba_reference_detection_verified
        and (p.operating_state not in STATIONARY or p.background_dba<=25)
    }
    literal_ready = all((state,point) in separation for state in STATIONARY for point in PROBE_LOCATIONS)
    literal_moving = all((f"moving_{speed}",point) in separation for speed in SPEEDS for point in SIDES)
    return {
        "quiet":quiet, "strict_every_valid_run":strict, "natural":natural,
        "literal_tire_only":natural and config.lawful_ordinary_specific_tire_only_scope and literal_ready and literal_moving,
        "unresolved_exact_passby":not identified, "unresolved_source_separation":not literal_ready or not literal_moving,
    }


def score(configurations, runs, probes, verified_aggregate_us_bev_deliveries):
    names = {c.configuration:c for c in configurations}
    if len(names)!=len(configurations):
        raise ValueError("Production configuration counted twice")
    if len({(r.configuration,r.original_run,r.target_kph,r.side) for r in runs})!=len(runs):
        raise ValueError("Each original pass-by sample is counted once per microphone")
    runs_by,probes_by = defaultdict(list),defaultdict(list)
    for item in runs:
        runs_by[item.configuration].append(item)
    for item in probes:
        probes_by[item.configuration].append(item)
    amounts = {}
    for kind in ("quiet","strict_every_valid_run","natural","literal_tire_only"):
        proven = [a for a in configurations if inspect(a,runs_by[a.configuration],probes_by[a.configuration])[kind]]
        lines = len({c.model_line for c in proven if c.verified_us_deliveries_2036>0})
        units = sum(c.verified_us_deliveries_2036 for c in proven)
        amounts[f"{kind}_model_lines"]=lines
        amounts[f"{kind}_documented_deliveries"]=units
        amounts[f"{kind}_paired_market_event"]=lines>=2 and units>=1000
    market = verified_aggregate_us_bev_deliveries
    if market is not None and (market<=0 or amounts["quiet_documented_deliveries"]>market):
        raise ValueError("Aggregate sales must reconcile to known eligible configurations")
    amounts["market_denominator_verified"] = market is not None
    amounts["more_than_half_of_all_verified_us_bev_deliveries"] = (
        market is not None and amounts["quiet_paired_market_event"] and 2*amounts["quiet_documented_deliveries"]>market
    )
    amounts["unresolved_dossier_passby_configuration_count"] = sum(
        inspect(a,runs_by[a.configuration],probes_by[a.configuration])["unresolved_exact_passby"] for a in configurations
    )
    return amounts


def examples():
    cfgs = tuple(ProductionConfig(k,k,True,500,True,True,False,True,False,False,True) for k in ("A","B"))
    runs = tuple(PassBy(c.configuration,f"physical-{n}",v,v,side,True,7.5,1.2,40,54 if n<2 else 55,True)
        for c in cfgs for v in SPEEDS for side in SIDES for n in range(3))
    stationary = tuple(LiteralProbe(c.configuration,p,s,2,True,25,True,True,True)
        for c in cfgs for s in STATIONARY for p in PROBE_LOCATIONS)
    moving = tuple(LiteralProbe(c.configuration,p,f"moving_{s}",2,True,36,True,True,True)
        for c in cfgs for s in SPEEDS for p in SIDES)
    probes=stationary+moving

    def case(stock=cfgs,traces=runs,detection=probes,market=1800):
        return score(stock,traces,detection,market)

    return {
        "quiet_and_hypothetical_lawful_tire_only":case(),
        "over_55_in_one_run_preserves_median_only":case(traces=(*runs[:-1],replace(runs[-1],la_fast_maximum=55.1))),
        "no_default_exterior_entertainment_is_required":case(stock=(cfgs[0],replace(cfgs[1],default_exterior_entertainment_sound=True))),
        "third_repeat_with_excess_background_is_invalid":case(traces=(*runs[:-1],replace(runs[-1],background_dba=40.1))),
        "geometry_must_be_independently_matched":case(traces=(*runs[:-1],replace(runs[-1], distance_m=2))),
        "missing_pre_and_post_background_blocks_exact_comparison":case(
            traces=(*runs[:-1],replace(runs[-1],original_30_sec_pre_post_la_fast_background_recorded=False))
        ),
        "two_configurations_within_one_model_line_fail":case(stock=(cfgs[0],replace(cfgs[1],model_line="A"))),
        "no_proof_trim_and_tire_match":case(stock=(cfgs[0],replace(cfgs[1],production_acoustic_hardware_tires_and_settings_match=False))),
        "quiet_passes_when_total_market_share_is_unresolved":case(market=None),
        "999_units_fails":case(stock=(cfgs[0],replace(cfgs[1],verified_us_deliveries_2036=499))),
        "50_percent_exactly_is_not_majority":case(market=2000),
        "lacking_tire_only_permission_fails_but_natural_passes":case(stock=tuple(
            replace(c,lawful_ordinary_specific_tire_only_scope=False) for c in cfgs)),
        "inadequate_directional_standstill_detection":case(detection=(*stationary[:-1],*moving)),
        "unresolved_moving_source_separation":case(detection=(*probes[:-1],replace(probes[-1],confirmed_source_separation_at_limit=False))),
        "quiet_with_mandatory_alert_and_without_music":case(stock=tuple(replace(c,dedicated_alert_or_intentional_synthesis=True,
                                                        active_exterior_audio_source=True) for c in cfgs)),
    }
