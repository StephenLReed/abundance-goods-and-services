"""Deployment and optical qualification for paid garden paths."""

from dataclasses import dataclass

YEARS = {2035, 2036}


@dataclass(frozen=True)
class GardenVisitPanel:
    property_id: str
    seasonal_visits: int
    observer_recognition: float
    observer_recognition_lower: float
    verified_self_emission_and_matched_control: bool

    def passes(self):
        return (self.seasonal_visits >= 4 and self.observer_recognition >= .80
                and self.observer_recognition_lower > .70 and self.verified_self_emission_and_matched_control)


def observed(panels):
    return (len({p.property_id for p in panels}) == len(panels) >= 3
            and all(panel.passes() for panel in panels))


@dataclass(frozen=True)
class PathYear:
    site: str
    operator: str
    year: int
    actual_entry_independent_walker_groups: int
    first_turn_success: float
    marker_improvement: float
    marker_improvement_lower: float
    plant_mean_lux: float
    plant_minimum_lux: float
    plant_vertical_minimum_lux: float
    strongest_ambient_control_lux: float
    feature_recognition: float
    noninferiority_lower_difference: float
    minimum_observations_per_arm: int
    contribution_independently_above_dark: bool
    compliant_frozen_geometry_and_fixture_off_control: bool
    independent_paid_record: bool
    weeks: int
    plant_only_qualifying_hours_share: float
    powered_qualifying_hours_share: float
    powered_mean_lux: float
    powered_minimum_lux: float
    powered_vertical_lux: float
    tree_contribution_share: float
    trees_at_least_two_meters: int

    def marker(self):
        return (self.compliant_frozen_geometry_and_fixture_off_control
                and self.actual_entry_independent_walker_groups >= 2 and self.first_turn_success >= .85
                and self.marker_improvement >= .15 and self.marker_improvement_lower > 0)

    def supplemental(self):
        return (self.marker() and self.plant_mean_lux >= .01 and self.plant_minimum_lux >= .002
                and self.contribution_independently_above_dark)

    def standalone(self):
        return (self.supplemental() and self.strongest_ambient_control_lux <= .005
                and self.plant_mean_lux >= 1 and self.plant_minimum_lux >= .2
                and self.plant_vertical_minimum_lux >= .1 and self.feature_recognition >= .9
                and self.noninferiority_lower_difference >= -.05 and self.minimum_observations_per_arm >= 30)

    def powered_service(self):
        return (self.compliant_frozen_geometry_and_fixture_off_control and self.powered_qualifying_hours_share >= .95
                and self.powered_mean_lux >= 1 and self.powered_minimum_lux >= .2 and self.powered_vertical_lux >= .1)

    def material_tree_contribution(self):
        return self.trees_at_least_two_meters >= 3 and self.tree_contribution_share >= .20


def paid_sites(panels, *, tree=False, powered=False):
    sites = {}
    for item in panels:
        if not item.independent_paid_record or item.weeks < 8:
            continue
        if powered:
            ready = item.powered_service()
        else:
            ready = (item.standalone() and item.plant_only_qualifying_hours_share >= .95
                     and (not tree or item.material_tree_contribution()))
        if ready:
            site = sites.setdefault((item.site, item.operator), set())
            site.add(item.year)
    qualifying = {(site, operator) for (site, operator), years in sites.items() if YEARS <= years}
    return (len({site for site, _ in qualifying}) >= 3
            and len({operator for _, operator in qualifying}) >= 3 and len(qualifying) >= 3)
