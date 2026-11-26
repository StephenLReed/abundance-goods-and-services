"""Audit distinct remediation outcomes and measured component attribution."""

from dataclasses import dataclass
from datetime import date
from math import isfinite


YEARS = {2035, 2036}
CUTOFF = date(2038, 9, 30)
MEDIA = {"soil", "river", "waste"}


@dataclass(frozen=True)
class SoilSite:
    site_id: str
    independent_operator_or_customer: str
    uniquely_treated_acres: float
    original_depth_volume_or_mass_and_authorized_use: bool
    approved_closure_and_limitations_verified: bool
    function_seasons_independently_verified: tuple[str, ...]
    latest_qualifying_function_season_year: int
    pollutant_rebound_byproducts_and_transfers_audited: bool

    def qualifies(self):
        return (
            self.site_id and self.independent_operator_or_customer and isfinite(self.uniquely_treated_acres)
            and self.uniquely_treated_acres > 0 and self.original_depth_volume_or_mass_and_authorized_use
            and self.approved_closure_and_limitations_verified
            and len({season for season in self.function_seasons_independently_verified if season}) >= 2
            and self.latest_qualifying_function_season_year in YEARS
            and self.pollutant_rebound_byproducts_and_transfers_audited
        )


@dataclass(frozen=True)
class Soil:
    sites: tuple[SoilSite, ...]
    geographic_overlap_and_operating_control_resolved: bool

    def passes(self):
        qualified = [site for site in self.sites if site.qualifies()]
        identifiers = {site.site_id for site in qualified}
        return (
            self.geographic_overlap_and_operating_control_resolved
            and len(identifiers) == len(qualified) and len(identifiers) >= 3
            and len({site.independent_operator_or_customer for site in qualified}) >= 2
            and sum(site.uniquely_treated_acres for site in qualified) >= 10
        )


@dataclass(frozen=True)
class RiverYear:
    water_year: int
    downstream_station: str
    same_hydrology_baseline_load: float
    measured_integrated_load: float
    lower95_reduction: float

    def passes(self):
        if not (
            self.downstream_station and all(isfinite(x) for x in (
                self.same_hydrology_baseline_load, self.measured_integrated_load, self.lower95_reduction
            )) and self.same_hydrology_baseline_load > 0 and self.measured_integrated_load >= 0
        ):
            return False
        point = (self.same_hydrology_baseline_load - self.measured_integrated_load) / self.same_hydrology_baseline_load
        return .30 <= self.lower95_reduction <= point


@dataclass(frozen=True)
class River:
    watershed: str
    pollutant: str
    water_years: tuple[RiverYear, ...]
    affected_station_distances_km: dict[str, float]
    independent_anchor_flow_and_no_serial_double_count: bool
    prespecified_impaired_baseline_and_sustained_beneficial_use_by_2036: bool
    pollutant_fate_and_residual_exposure_audited: bool

    def passes(self):
        locations = self.affected_station_distances_km
        return (
            self.watershed and self.pollutant and len(self.water_years) == 2
            and {r.water_year for r in self.water_years} == YEARS
            and len({r.downstream_station for r in self.water_years}) == 1
            and all(r.passes() for r in self.water_years)
            and len(locations) >= 2 and all(k and isfinite(v) for k, v in locations.items())
            and max(locations.values()) - min(locations.values()) >= 10
            and self.independent_anchor_flow_and_no_serial_double_count
            and self.prespecified_impaired_baseline_and_sustained_beneficial_use_by_2036
            and self.pollutant_fate_and_residual_exposure_audited
        )


@dataclass(frozen=True)
class WasteYear:
    year: int
    unique_ingress_wet_short_tons: float
    baseline_terminal_mass_common_moisture: float
    observed_terminal_mass_common_moisture: float
    baseline_terminal_dry_residual: float
    observed_terminal_dry_residual: float
    conservative_disposal_reduction: float

    def passes(self):
        values = (self.unique_ingress_wet_short_tons, self.baseline_terminal_mass_common_moisture,
                  self.observed_terminal_mass_common_moisture, self.baseline_terminal_dry_residual,
                  self.observed_terminal_dry_residual, self.conservative_disposal_reduction)
        if not all(isfinite(n) and n >= 0 for n in values):
            return False
        base = self.baseline_terminal_mass_common_moisture
        return (
            self.unique_ingress_wet_short_tons >= 10_000 and base > 0
            and .20 <= self.conservative_disposal_reduction <= (base-self.observed_terminal_mass_common_moisture)/base
            and self.observed_terminal_dry_residual < self.baseline_terminal_dry_residual
        )


@dataclass(frozen=True)
class Waste:
    measured_years: tuple[WasteYear, ...]
    independent_source_and_feedstock_comparator_audited: bool
    independently_verified_no_material_increase_in_prespecified_serious_harms: bool
    residuals_and_displacement_boundary_audited: bool

    def passes(self):
        return (
            len(self.measured_years) == 2 and {y.year for y in self.measured_years} == YEARS
            and all(y.passes() for y in self.measured_years)
            and self.independent_source_and_feedstock_comparator_audited
            and self.independently_verified_no_material_increase_in_prespecified_serious_harms
            and self.residuals_and_displacement_boundary_audited
        )


@dataclass(frozen=True)
class Attribution:
    unit_and_population_id: str
    positive_measured_net_gain: float
    observed_gain_lost_without_component: float
    independently_audited_lower95_share: float
    matched_counterfactual_and_common_units_verified: bool

    def passes(self):
        return (
            self.unit_and_population_id and self.matched_counterfactual_and_common_units_verified
            and all(isfinite(x) for x in (self.positive_measured_net_gain, self.observed_gain_lost_without_component,
                                          self.independently_audited_lower95_share))
            and self.positive_measured_net_gain > 0
            and .10 <= self.independently_audited_lower95_share
            <= self.observed_gain_lost_without_component/self.positive_measured_net_gain
        )


@dataclass(frozen=True)
class Device:
    largest_dimension_mm: float
    actual_motion_independently_observed: bool
    boundary: str
    predeclared_fate_and_site_authorizations_verified: bool
    recovery_or_accountable_fate_meets_declared_limit: bool
    independent_increment: Attribution
    audited_compliant_unit_cost_reduction: float | None = None
    verified_equal_or_better_uptime_and_residual_harm: bool = False

    def passes(self, unit_id):
        return (
            isfinite(self.largest_dimension_mm) and 0 < self.largest_dimension_mm <= 10
            and self.actual_motion_independently_observed and self.boundary in {"open", "isolated"}
            and self.predeclared_fate_and_site_authorizations_verified
            and self.recovery_or_accountable_fate_meets_declared_limit
            and self.independent_increment.unit_and_population_id == unit_id
            and self.independent_increment.passes()
        )


@dataclass(frozen=True)
class Lane:
    service_id: str
    endpoint: Soil | River | Waste
    evidence_date: date
    actual_us_service_and_contract_sale_or_appropriation_verified: bool
    unit_and_population_id: str
    managed_biological_increment: Attribution | None = None
    device: Device | None = None
    matched_no_mote_performance_and_audit_verified: bool = False

    def medium(self):
        return {Soil: "soil", River: "river", Waste: "waste"}[type(self.endpoint)]

    def passes(self):
        return (
            self.service_id and self.unit_and_population_id and self.evidence_date <= CUTOFF
            and self.actual_us_service_and_contract_sale_or_appropriation_verified and self.endpoint.passes()
        )


def resolve(lanes, *, search_complete=False):
    if len({x.service_id for x in lanes}) != len(lanes):
        raise ValueError("Use one independent record per operating service.")
    managed, opened, isolated, matched, better = set(), set(), set(), set(), set()
    for lane in lanes:
        if not lane.passes():
            continue
        kind = lane.medium()
        if lane.matched_no_mote_performance_and_audit_verified and lane.device is None:
            matched.add(kind)
        bio = lane.managed_biological_increment
        if bio is None or bio.unit_and_population_id != lane.unit_and_population_id or not bio.passes():
            continue
        managed.add(kind)
        dev = lane.device
        if dev is None or not dev.passes(lane.unit_and_population_id):
            continue
        if dev.boundary == "isolated":
            isolated.add(kind)
        else:
            opened.add(kind)
            if (dev.audited_compliant_unit_cost_reduction is not None
                    and .20 <= dev.audited_compliant_unit_cost_reduction <= 1
                    and dev.verified_equal_or_better_uptime_and_residual_harm):
                better.add(kind)
    def verdict(found):
        return "verified" if found else "not_observed" if search_complete else "unresolved"
    return dict(managed_all=verdict(managed == MEDIA), open_any=verdict(opened), open_all=verdict(opened == MEDIA),
                ordered_contained="superseded" if opened else verdict(isolated) if search_complete else "unresolved",
                ordered_no_mote="superseded" if opened == MEDIA else verdict(matched==MEDIA) if search_complete else "unresolved",
                managed_media=sorted(managed), open_media=sorted(opened), isolated_media=sorted(isolated),
                cost_uptime_extension=sorted(better))
