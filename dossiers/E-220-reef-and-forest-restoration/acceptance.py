"""Resolve habitat outcomes without replacing registered sites or controls."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite
from collections import defaultdict


CUTOFF=date(2038,9,30)
TARGET=date(2036,12,31)
AREAS={"reef":1,"forest":1000}  # Hectares and acres respectively.
FUNCTION_GATES={
    "reef":{"direct_complexity_fraction":.10,"native_12m_recruit_density_fraction":.25,"net_framework_height":0},
    "forest":{"normalized_erosion_or_runoff_reduction":.20,"native_understory_points":10,"native_occupancy_points":15},
}
CHALLENGES={"reef":{"heat","storm"},"forest":{"drought","fire"}}


def anniversary(day,years):
    try:
        return day.replace(year=day.year+years)
    except ValueError:
        return day.replace(year=day.year+years,day=28)


@dataclass(frozen=True)
class SiteResult:
    site_id: str
    native_cover_gain_points: float
    independently_observed_function_advantage: float
    site_function_lower95: float
    independent_matching_and_safeguards_verified: bool


@dataclass(frozen=True)
class Survey:
    monitoring_year: int
    measured_on: date
    evidence_date: date
    results: tuple[SiteResult, ...]
    project_area_and_predeclared_controls_unchanged: bool
    lower95_native_cover_gain_points: float
    lower95_function_advantage: float
    area_weighted_intervals_and_calibration_verified: bool
    forest_control_cover_gain_points: float | None = None
    forest_credible_control_growth: str = ""
    forest_relative_assisted_cover_advantage_lower95: float | None = None
    forest_assisted_cover_advantage_points_lower95: float | None = None
    independently_verified_positive_net_framework_gain: bool = False


@dataclass(frozen=True)
class Challenge:
    site_id: str
    event_type: str
    event_date: date
    event_meets_prespecified_materiality_and_independent_record: bool
    same_affected_site_meets_full_relevant_standard_after_challenge: bool
    verification_date: date


@dataclass(frozen=True)
class Project:
    project_id: str
    habitat: str
    pathway: str
    first_material_action_on: date
    original_approved_area_by_site: dict[str,float]
    preregistered_or_independently_reconstructed_before_outcomes: bool
    permitted_us_including_territories_and_disturbance_baseline_verified: bool
    predeclared_function_metric: str
    surveys: tuple[Survey,...]
    challenges: tuple[Challenge,...]=()
    independently_verified_paid_or_appropriated_work_and_monitoring_years: tuple[int,...]=()
    matched_stewardship_without_material_stock_added_verified: bool=False

    def independent_eligible_frame(self):
        if self.habitat not in AREAS or self.pathway not in {"assisted","stewardship"}:
            return False
        areas=self.original_approved_area_by_site
        return (bool(self.project_id) and self.first_material_action_on<=date(2031,12,31)
                and self.preregistered_or_independently_reconstructed_before_outcomes
                and self.permitted_us_including_territories_and_disturbance_baseline_verified
                and len(areas)>=3 and all(k and isfinite(v) and v>0 for k,v in areas.items())
                and sum(areas.values())>=AREAS[self.habitat]
                and self.predeclared_function_metric in FUNCTION_GATES[self.habitat]
                and (self.pathway!="stewardship" or self.matched_stewardship_without_material_stock_added_verified))

    def survey_pass(self,s):
        n=s.monitoring_year
        start=self.first_material_action_on
        sites={x.site_id:x for x in s.results}
        if not (
            anniversary(start,n-1)<s.measured_on<=min(TARGET,anniversary(start,n))
            and s.measured_on<=s.evidence_date<=CUTOFF
            and s.project_area_and_predeclared_controls_unchanged
            and s.area_weighted_intervals_and_calibration_verified
            and len(sites)==len(s.results) and sites.keys()==self.original_approved_area_by_site.keys()
            and all(x.independent_matching_and_safeguards_verified and x.site_function_lower95>0
                    and x.site_function_lower95<=x.independently_observed_function_advantage
                    and isfinite(x.native_cover_gain_points) and -100<=x.native_cover_gain_points<=100
                    for x in sites.values())
        ):
            return False
        total=sum(self.original_approved_area_by_site.values())
        criteria=FUNCTION_GATES[self.habitat][self.predeclared_function_metric]
        cover=sum(k*sites[i].native_cover_gain_points for i,k in self.original_approved_area_by_site.items())/total
        function=sum(k*sites[i].independently_observed_function_advantage for i,k
                     in self.original_approved_area_by_site.items())/total
        if not (.0<s.lower95_function_advantage<=function and s.lower95_function_advantage>=criteria
                and 5<=s.lower95_native_cover_gain_points<=cover):
            return False
        if self.predeclared_function_metric=="net_framework_height":
            return s.independently_verified_positive_net_framework_gain
        if self.habitat=="reef" or self.pathway=="stewardship":
            return True
        if s.forest_control_cover_gain_points is None or not isfinite(s.forest_control_cover_gain_points):
            return False
        control=s.forest_control_cover_gain_points
        if s.forest_credible_control_growth=="positive" and control>0:
            bound=s.forest_relative_assisted_cover_advantage_lower95
            return bound is not None and .20<=bound<=(cover-control)/control
        if s.forest_credible_control_growth=="flat_or_negative" and control<=0:
            bound=s.forest_assisted_cover_advantage_points_lower95
            return bound is not None and 5<=bound<=cover-control
        return False

    def resolve(self):
        observed={s.monitoring_year:s for s in self.surveys}
        if len(observed)!=len(self.surveys):
            raise ValueError("Only one frozen observation per monitoring year.")
        passes={year for year,s in observed.items() if year in {4,5,9,10}
                and self.independent_eligible_frame() and self.survey_pass(s)}
        rapid={4,5}<=passes
        durable=False
        if rapid and self.first_material_action_on<=date(2026,12,31) and {9,10}<=passes:
            terminal=observed[10].measured_on
            required=[c for c in self.challenges if c.site_id in self.original_approved_area_by_site
                      and c.event_type in CHALLENGES[self.habitat]
                      and c.event_meets_prespecified_materiality_and_independent_record
                      and self.first_material_action_on<c.event_date<terminal]
            durable=bool(required) and all(c.same_affected_site_meets_full_relevant_standard_after_challenge
                and c.event_date<c.verification_date<=terminal for c in required)
        followup={y for y in self.independently_verified_paid_or_appropriated_work_and_monitoring_years
                  if self.first_material_action_on.year<y<=TARGET.year}
        return dict(rapid=rapid,durable=durable,continued_funded_rapid=rapid and len(followup)>=2,
                    supporting_years=sorted(passes))


def resolve(projects, *, search_complete=False):
    if len({p.project_id for p in projects})!=len(projects):
        raise ValueError("Audit each original project portfolio once.")
    groups=defaultdict(set)
    for p in projects:
        for endpoint,value in p.resolve().items():
            if endpoint!="supporting_years" and value:
                groups[p.pathway,endpoint].add(p.habitat)
    assisted=groups["assisted","rapid"]
    both=assisted==AREAS.keys()
    return dict(assisted_five_year_media=sorted(assisted),both_assisted=both,
                joint_continued_funded=groups["assisted","continued_funded_rapid"]==AREAS.keys(),
                joint_ten_year_through_challenge=groups["assisted","durable"]==AREAS.keys(),
                stewardship_five_year_media=sorted(groups["stewardship","rapid"]),
                ordered_joint_stewardship="superseded" if both else "verified" if search_complete
                and groups["stewardship","rapid"]==AREAS.keys() else "not_observed" if search_complete else "unresolved")
