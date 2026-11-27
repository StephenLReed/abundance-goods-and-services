"""Score separately audited 2036 art-change, group choice and district deployment evidence."""

from collections import Counter, defaultdict
from dataclasses import dataclass

QUARTERS=(2,4)


def proportion(correct,total,num=9,den=10):
    return 0<total and num*total<=den*correct<=den*total


@dataclass(frozen=True)
class Site:
    key: str
    provider: str
    quarter: int
    family: str
    independently_paid_occupied_with_ordinary_outputs_and_safe_scope: bool
    active_weeks: int
    original_observed_jobs: int
    correct_first_jobs: int
    actual_distinct_states: int
    valid_contextual_or_real_material_change_and_observed_readability: bool
    fixed_district: str | None=None
    rail_motion_separately_qualified: bool=False
    approved_private_episodes: int=0
    approved_shared_episodes: int=0

    def passed(self):
        floor={"wall":6,"sculpture":6,"facade":20}.get(self.family)
        if floor is None:
            return False
        state_minimum=2 if self.family=="wall" else 3
        return (self.quarter in QUARTERS and self.independently_paid_occupied_with_ordinary_outputs_and_safe_scope
                and self.active_weeks>=6 and self.actual_distinct_states>=state_minimum
                and self.valid_contextual_or_real_material_change_and_observed_readability
                and self.original_observed_jobs>=floor and self.correct_first_jobs>=(6 if self.family=="wall" else 0)
                and proportion(self.correct_first_jobs,self.original_observed_jobs))


@dataclass(frozen=True)
class Job:
    key: str
    site: str
    class_name: str
    verified_correct_original_result: bool
    original_assigned_to_independent_rail_motion: bool=False


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    family: str
    original_ids: frozenset[str]
    jobs: tuple[Job,...]
    independent_regular_paid_observation_and_registered_original_scope: bool
    named_change_classes: frozenset[str]=frozenset()
    varying_authentic_context_input_included: bool=False
    independent_registered_conflicts: int=0
    original_conflicts_accepted_by_all: int=0
    scope_all_vetoes_honored_halt_and_private_alternative: bool=False
    cluster_aware_lower95_gain: float=0
    matched_host_only_gain: float=0

    def __post_init__(self):
        if len(self.jobs)!=len(self.original_ids) or {j.key for j in self.jobs}!=self.original_ids:
            raise ValueError("Retain original scheduled, missed, and controlled art changes.")

    def passed(self):
        if (self.quarter not in QUARTERS or self.family not in ("wall","sculpture","facade")
                or not self.independent_regular_paid_observation_and_registered_original_scope):
            return False
        if self.family=="wall":
            controls=[j for j in self.jobs if j.class_name=="control"]
            changes=[j for j in self.jobs if j.class_name!="control"]
            if (len(changes)<200 or len({j.site for j in changes})<50
                    or any(n>5 for n in Counter(j.site for j in changes).values())
                    or len(self.named_change_classes)<2 or "control" in self.named_change_classes
                    or {j.class_name for j in changes}!=self.named_change_classes
                    or not self.varying_authentic_context_input_included
                    or not proportion(sum(j.verified_correct_original_result for j in controls),len(controls))):
                return False
            for c in self.named_change_classes:
                rows=[j for j in changes if j.class_name==c]
                if len(rows)<50 or not proportion(sum(j.verified_correct_original_result for j in rows),len(rows)):
                    return False
            return True
        return len(self.jobs)>=100 and proportion(sum(j.verified_correct_original_result for j in self.jobs),len(self.jobs))

    def facade_building(self,site):
        rows=[j for j in self.jobs if j.site==site]
        return len(rows)>=20 and proportion(sum(j.verified_correct_original_result for j in rows),len(rows))

    def rail(self):
        rows=[j for j in self.jobs if j.original_assigned_to_independent_rail_motion]
        return len(rows)>=100 and proportion(sum(j.verified_correct_original_result for j in rows),len(rows))

    def negotiation(self):
        return (self.family=="wall" and self.independent_registered_conflicts>=100
                and proportion(self.original_conflicts_accepted_by_all,self.independent_registered_conflicts,3,4)
                and self.scope_all_vetoes_honored_halt_and_private_alternative
                and .10<=self.matched_host_only_gain<=1 and 0<self.cluster_aware_lower95_gain<=self.matched_host_only_gain)


@dataclass(frozen=True)
class District:
    key: str
    provider: str
    frozen_eligible_building_ids: frozenset[str]
    independent_boundaries_and_all_building_classes_accounted: bool


def grouped(rows,minimum,combined):
    groups=defaultdict(set)
    for s in rows:
        groups[s.provider].add(s.key)
    result=[v for v in groups.values() if len(v)>=minimum]
    return len(result)>=2 and len(set().union(*result))>=combined


def score(sites,audits,districts=(),*,matched_curation=False,matched_static=False):
    if (len({(a.family,a.provider,a.quarter) for a in audits})!=len(audits)
            or len({(s.family,s.key,s.provider,s.quarter) for s in sites})!=len(sites)):
        raise ValueError("Use distinct original site and family audits per quarter.")
    valid={(a.family,a.provider,a.quarter):a for a in audits if a.passed()}
    earned={q:{f:[s for s in sites if s.quarter==q and s.family==f and s.passed() and (f,s.provider,q) in valid]
               for f in ("wall","sculpture","facade")} for q in QUARTERS}
    wall=all(grouped(earned[q]["wall"],100,1000) for q in QUARTERS)
    sculpture=all(grouped(earned[q]["sculpture"],3,10) for q in QUARTERS)
    for q in QUARTERS:
        earned[q]["facade"]=[s for s in earned[q]["facade"] if valid["facade",s.provider,q].facade_building(s.key)]
    facade=all(grouped(earned[q]["facade"],3,6) for q in QUARTERS)
    private=wall and all(grouped((s for s in earned[q]["wall"] if s.approved_private_episodes>=3),100,1000) for q in QUARTERS)
    shared=wall and all(grouped((s for s in earned[q]["wall"] if s.approved_shared_episodes>=3
                                  and valid["wall",s.provider,q].negotiation()),100,1000) for q in QUARTERS)
    rail=sculpture and all(grouped((s for s in earned[q]["sculpture"] if s.rail_motion_separately_qualified and valid["sculpture",s.provider,q].rail()),3,10) for q in QUARTERS)
    district_qualified=[]
    for district in districts:
        denominator=district.frozen_eligible_building_ids
        if len(denominator)<30 or not district.independent_boundaries_and_all_building_classes_accounted:
            continue
        if all(len({s.key for s in earned[q]["facade"]
                    if s.fixed_district==district.key and s.provider==district.provider and s.key in denominator})*10>=len(denominator)
               for q in QUARTERS):
            district_qualified.append(district)
    district=facade and len({d.key for d in district_qualified})>=2 and len({d.provider for d in district_qualified})>=2
    three=wall and sculpture and facade
    curated=not three and matched_curation
    return dict(wall=wall,sculpture=sculpture,facade=facade,all_three=three,private=private,shared=shared,rail=rail,
                two_districts=district,three_and_shared=three and shared,detailed=three and shared and rail and district,
                ordered_curated=curated,ordered_static=not three and not curated and matched_static)
