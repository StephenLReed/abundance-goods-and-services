"""Score synthetic E-109 ground observation and glint records."""
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from itertools import combinations

END = date(2036,12,31)


@dataclass(frozen=True)
class Arc:
    original_plane: str
    matched_fleet_ephemeris: bool
    measured_simultaneous_points: int
    points_recovered_unaided_or_by_validated_contrast: int
    true_visible_ridge_peak_deg: float
    projected_midpoint_tangent_deg: float
    median_neighbour_separation_deg: float


@dataclass(frozen=True)
class Night:
    original_date: date
    site_latitude_deg_north: float
    predeclared_seasonal_window: str
    minutes_after_true_local_sunset: float
    cloud_clear: bool
    original_120_degree_west_sector: bool
    contemporary_fleet_and_orbit_evidence: bool
    calibrated_photometry_and_background: bool
    observer_or_independent_star_and_unaided_controls: bool
    common_angular_segment_deg: float
    ordered_no_crossing: bool
    arcs: tuple[Arc,...]
    original_site_id: str = "preregistered_reference_station"


def close_tangents(arcs):
    return all(
        abs((a.projected_midpoint_tangent_deg-b.projected_midpoint_tangent_deg+90)%180-90) <= 15
        for a,b in combinations(arcs,2)
    )


def night_scope(night):
    original = [
        arc for arc in night.arcs if arc.matched_fleet_ephemeris
        and arc.measured_simultaneous_points >= 5 and 1 <= arc.median_neighbour_separation_deg <= 2.4
    ]
    visible = [arc for arc in original if arc.points_recovered_unaided_or_by_validated_contrast>=5]
    original_identities = (
        len({a.original_plane for a in original}) == len(original) <= 8
        and all(0 <= a.points_recovered_unaided_or_by_validated_contrast <= a.measured_simultaneous_points
                for a in original)
    )
    independent_geometry = (
        night.original_date <= END and 31 <= night.site_latitude_deg_north <= 33
        and 30 <= night.minutes_after_true_local_sunset <= 60 and night.cloud_clear
        and night.original_120_degree_west_sector and night.contemporary_fleet_and_orbit_evidence
        and night.common_angular_segment_deg >= 15 and night.ordered_no_crossing
        and original_identities and len(original) >= 6 and close_tangents(original)
    )
    visual_ridges = (
        len(visible) >= 6 and 10 <= min(a.true_visible_ridge_peak_deg for a in visible) <= 30
        and 40 <= max(a.true_visible_ridge_peak_deg for a in visible) <= 60
    )
    observed = (
        independent_geometry and night.calibrated_photometry_and_background
        and night.observer_or_independent_star_and_unaided_controls and visual_ridges
    )
    return {"matched_instrumental_geometry":independent_geometry, "qualifying_unaided_scene":observed,
            "qualifying_all_eight":observed and len(visible)==8}


def campaign_scope(nights):
    by_site = defaultdict(list)
    for night in nights:
        if night_scope(night)["qualifying_unaided_scene"]:
            by_site[night.original_site_id].append(night)
    return any(
        len({night.original_date for night in site}) >= 10
        and len({night.predeclared_seasonal_window for night in site}) >= 2
        for site in by_site.values()
    )


@dataclass(frozen=True)
class TrackNight:
    original_identity: str
    window: str
    sample_seconds: float
    calibrated: bool
    flux_over_local_baseline: float
    transient_seconds: float
    visible_above_local_threshold: bool
    comparison_stars_showed_matching_variation: bool


def glint_scope(records):
    valid = [r for r in records if r.calibrated and 0 < r.sample_seconds <= .25]
    identity = (
        len(valid) >= 100 and len({r.window for r in valid}) >= 2
        and len({r.original_identity for r in records}) == len(records)
    )
    flashes = sum(
        r.flux_over_local_baseline >= 10**.8 and 0 < r.transient_seconds < 3
        and r.visible_above_local_threshold and not r.comparison_stars_showed_matching_variation
        for r in valid
    )
    fraction = flashes/len(valid) if valid else None
    upper_if_independent_zero = 1-.05**(1/len(valid)) if valid and flashes==0 else None
    return {
        "original_tracks":len(records), "calibrated_valid_tracks":len(valid),
        "visible_qualifying_glints":flashes, "observed_fraction":fraction,
        "observed_low_glint":identity and fraction < .01,
        "observed_frequent_glint":identity and fraction >= .05,
        "illustrative_independent_one_sided_95pct_upper_if_zero":upper_if_independent_zero
    }


def examples():
    arcs = tuple(Arc(str(i),True,5,5,height,-5+i*1.4,1.1+i*0.13)
                 for i,height in enumerate((22,27,34,39,46,51)))
    reference = Night(date(2036,10,15),32,"autumn",45,True,True,True,True,True,16,True,arcs)
    nights = tuple(
        replace(reference,original_date=date(2036,month,d),predeclared_seasonal_window=label)
        for month,label in ((2,"winter"),(10,"autumn")) for d in range(11,16)
    )
    low = tuple(TrackNight(str(i),"winter" if i<50 else "autumn",.20,True,1.1,1,True,False)
                for i in range(100))
    glint = replace(low[0],flux_over_local_baseline=7,transient_seconds=2)
    return {
        "night":{
            "six_real_visible_arcs":night_scope(reference),
            "sensitive_imaging_without_comparable_visual_control":night_scope(replace(
                reference,observer_or_independent_star_and_unaided_controls=False)),
            "projected_length_14_45_degrees":night_scope(replace(reference,common_angular_segment_deg=14.45)),
            "visible_extremum_above_allowed_band":night_scope(replace(
                reference,arcs=(*arcs[:-1],replace(arcs[-1],true_visible_ridge_peak_deg=68)))),
            "externally_deployed_fleet_identity_missing":night_scope(replace(
                reference,contemporary_fleet_and_orbit_evidence=False)),
        },
        "campaign":{
            "ten_clear_nights_across_two_windows":campaign_scope(nights),
            "ten_images_but_nine_unique_nights":campaign_scope((*nights[:-1],nights[0])),
            "ten_original_nights_but_only_one_window":campaign_scope(
                tuple(replace(n,predeclared_seasonal_window="autumn") for n in nights)),
            "two_alternating_sites_each_missing_a_window":campaign_scope(
                tuple(replace(n,original_site_id=n.predeclared_seasonal_window) for n in nights)),
        },
        "glint":{
            "zero_visible_flashes_in_100":glint_scope(low),
            "five_original_valid_visible_flashes":glint_scope(tuple(
                replace(glint,original_identity=row.original_identity) if i<5 else row for i,row in enumerate(low))),
            "target_and_comparison_stars_vary":glint_scope(tuple(
                replace(glint,original_identity=row.original_identity,comparison_stars_showed_matching_variation=True)
                if i<5 else row for i,row in enumerate(low))),
        }
    }
