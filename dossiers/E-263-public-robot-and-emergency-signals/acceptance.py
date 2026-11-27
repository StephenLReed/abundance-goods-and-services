"""Score verified public signaling trials and original first encounters."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import combinations
from fractions import Fraction

GROUPS = ("low_vision", "color_vision", "no_compatible_receiver")
FAMILIES = {"robot": (1, 6, 5), "area": (60, 90, 30)}


@dataclass(frozen=True)
class Transition:
    original_id: str
    covered_cases: frozenset[str]
    confirmed_scope_and_fields: bool
    physical_seconds: float | None
    digital_seconds: float | None

    def valid(self, limit):
        return (self.confirmed_scope_and_fields and self.physical_seconds is not None
                and 0 <= self.physical_seconds <= limit and self.digital_seconds is not None
                and 0 <= self.digital_seconds <= limit)


@dataclass(frozen=True)
class Decision:
    original_id: str
    groups: frozenset[str]
    correct: bool
    from_source_seconds: float | None
    from_cue_seconds: float | None
    cue_observed: bool = True
    weight: Fraction = Fraction(1)

    def valid(self, source, cue):
        return (self.correct and self.cue_observed and self.from_source_seconds is not None
                and 0 <= self.from_source_seconds <= source and self.from_cue_seconds is not None
                and 0 <= self.from_cue_seconds <= min(cue, self.from_source_seconds))


@dataclass(frozen=True)
class Family:
    name: str
    transitions: tuple[Transition, ...]
    covered_case_requirements: frozenset[str]
    decisions: tuple[Decision, ...]
    decisions_no_personal_receiver: tuple[Decision, ...]

    def qualifies(self, implementations):
        render, _, _ = FAMILIES[self.name]
        population = len(self.transitions)
        cases = (self.covered_case_requirements | set(implementations)
                 | {"critical", "concurrent", "stale", "conflict"})
        return (unique(self.transitions) and population >= 30 and bool(self.covered_case_requirements)
                and all(sum(name in t.covered_cases for t in self.transitions) >= 5 for name in cases)
                and 100 * sum(t.valid(render) for t in self.transitions) >= 95 * population)


@dataclass(frozen=True)
class Site:
    operator: str
    public_site: str
    implementations: frozenset[str]
    start: date
    authorized_routine_and_scope_verified: bool
    linked_physical_and_digital: bool
    app_free_physical_base: bool
    original_audit_verified: bool
    families: tuple[Family, ...]
    exact_color_authorized_and_verified: bool
    distinct_wearable_response_verified: bool
    independent_presentations: bool = False

    def qualifies(self, without_receiver=False, separate=False):
        families = {f.name: f for f in self.families}
        if (not self.operator or not self.public_site or len(families) != len(self.families)
                or set(families) != set(FAMILIES) or not self.authorized_routine_and_scope_verified
                or not (self.independent_presentations if separate else self.linked_physical_and_digital)
                or not self.app_free_physical_base
                or not self.original_audit_verified or len(self.implementations) < 2 or self.start.year != 2036
                or (self.start+timedelta(days=89)).year != 2036):
            return False
        if not all(f.qualifies(self.implementations) for f in self.families):
            return False
        if not panel_result(families, False):
            return False
        if without_receiver:
            primary_ids = {x.original_id for f in self.families for x in f.decisions}
            if any(x.original_id in primary_ids for f in self.families for x in f.decisions_no_personal_receiver):
                return False
            return panel_result(families, True)
        return True


def unique(records):
    ids = [r.original_id for r in records]
    return all(ids) and len(ids) == len(set(ids))


def weighted_pass(records, percent):
    return (all(item.weight > 0 for item, _ in records)
            and 100 * sum(item.weight for item, valid in records if valid)
            >= percent * sum(item.weight for item, _ in records))


def panel_result(families, without_receiver):
    outcomes = []
    for name, family in families.items():
        _, source, cue = FAMILIES[name]
        records = family.decisions_no_personal_receiver if without_receiver else family.decisions
        assessed = [(item, item.valid(source, cue)) for item in records]
        outcomes.extend(assessed)
        if len(records) < 50 or not weighted_pass(assessed, 85):
            return False
        for group in GROUPS:
            members = [row for row in assessed if group in row[0].groups]
            if len(members) < 20 or not weighted_pass(members, 80):
                return False
    return len(outcomes) >= 100 and unique([row[0] for row in outcomes]) and weighted_pass(outcomes, 90)


def participant_ids(site, without_receiver):
    original = {d.original_id for f in site.families for d in f.decisions}
    if without_receiver:
        original.update(d.original_id for f in site.families for d in f.decisions_no_personal_receiver)
    return original


def pairs(sites, without_receiver=False, exact=False, wearable=False, separate=False):
    ids = [s.public_site for s in sites]
    if len(set(ids)) != len(ids):
        return ()
    candidates = [s for s in sites if s.qualifies(without_receiver, separate)
                  and (not (exact or wearable) or s.exact_color_authorized_and_verified)
                  and (not wearable or s.distinct_wearable_response_verified)]
    return tuple((a.public_site, b.public_site) for a,b in combinations(candidates, 2)
                 if a.operator != b.operator and a.start == b.start
                 and len(a.implementations | b.implementations) >= 3
                 and participant_ids(a, without_receiver).isdisjoint(participant_ids(b, without_receiver)))


def fixture(site_num, robot_count, area_count, timely_robot, timely_area, without_receiver, exact, wearable):
    ids = frozenset(("shared", f"adapter-{site_num}"))
    fault_labels = ("critical", "concurrent", "stale", "conflict", "power", "crowd", "glare", "delay")
    site_id = f"site-{site_num}"
    family_data = []
    for name, correct, timely in (("robot", robot_count, timely_robot), ("area", area_count, timely_area)):
        limit, source, cue = FAMILIES[name]
        states = ("idle","operating","changed_control","unavailable","unknown","restored") if name == "robot" else (
            "issue","update","correct","expiry","cancel","all_clear")
        required = frozenset((*fault_labels,*states))
        transitions = tuple(Transition(str(i), frozenset((sorted(ids)[i % 2], states[i//5],
                            fault_labels[i % 8], fault_labels[(i+4) % 8])), True,
                            limit, limit if i < timely else None) for i in range(30))

        def panel(prefix, accepted):
            return tuple(Decision(f"{site_id}-{name}-{prefix}-{i}",frozenset((GROUPS[i % 3],)),
                                  i < accepted,source,cue) for i in range(72))

        family_data.append(Family(name,transitions,required,panel("full",correct),
                                  panel("app_free",without_receiver)))
    return Site(f"owner-{site_num}",site_id,ids,date(2036,7,1),True,True,True,True,
                tuple(family_data),exact,wearable)


def self_test():
    a,b=(fixture(i,67,68,29,29,65,True,True) for i in (1,2))
    assert pairs((a,b),without_receiver=True,wearable=True)
    assert not pairs((a,replace(b,implementations=a.implementations)))
    assert not pairs((a,replace(b,operator=a.operator)))
    assert not pairs((a,fixture(2,65,64,29,29,67,True,True)))  # 129 of 144 misses the total.
    assert not pairs((a,fixture(2,72,72,28,30,72,True,True)))
    assert not pairs((a,fixture(2,68,68,29,29,60,True,True)),without_receiver=True)
    assert not pairs((a,replace(b,exact_color_authorized_and_verified=False)),wearable=True)
    family=b.families[0]
    failures = {0,3,6,9,12}
    skewed=tuple(replace(x, correct=i not in failures) for i,x in enumerate(family.decisions))
    assert not pairs((a,replace(b,families=(replace(family,decisions=skewed),b.families[1]))))
    weighted = tuple(replace(x, weight=Fraction(9)) if not x.correct else x for x in family.decisions)
    assert not pairs((a,replace(b,families=(replace(family,decisions=weighted),b.families[1]))))
    changed=replace(family.decisions[0],from_cue_seconds=5.01)
    assert not changed.valid(6,5)


if __name__=="__main__":
    self_test()
