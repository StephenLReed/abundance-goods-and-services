"""Score scheduled civil aviation service records after independent validation."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import combinations

YEAR = 2036


@dataclass(frozen=True)
class Assignment:
    original_id: str
    day: date
    on_time_accepted: bool
    shared_assignment: bool
    simultaneous_aircraft: int
    substantive_air_work: bool = True


@dataclass(frozen=True)
class Program:
    controlling_operator: str
    program: str
    market: str
    start: date
    scope_verified: bool
    original_ledger_verified: bool
    paid: bool
    privacy_verified: bool
    assignments: tuple[Assignment, ...]

    def qualifies(self, service):
        thresholds = {"delivery": (200, 90), "inspection": (30, 85)}
        if service not in thresholds:
            return False
        minimum, percent = thresholds[service]
        original_ids = [item.original_id for item in self.assignments]
        if (not self.controlling_operator or not self.program or not self.market
                or not self.scope_verified or not self.original_ledger_verified
                or not all(original_ids) or len(set(original_ids)) != len(original_ids)
                or self.start.year != YEAR or (self.start+timedelta(days=89)).year != YEAR
                or len(self.assignments) < minimum
                or service == "delivery" and not self.paid
                or service == "inspection" and not self.privacy_verified):
            return False
        successful_blocks = set()
        work_blocks = set()
        accepted = 0
        for item in self.assignments:
            elapsed = (item.day - self.start).days
            if not 0 <= elapsed < 90:
                return False
            coordinated = item.shared_assignment and item.simultaneous_aircraft >= 2 and item.substantive_air_work
            if coordinated:
                work_blocks.add(elapsed // 30)
                if item.on_time_accepted:
                    accepted += 1
                    successful_blocks.add(elapsed // 30)
        repeated = successful_blocks if service == "delivery" else work_blocks
        return len(repeated) == 3 and 100 * accepted >= percent * len(self.assignments)


@dataclass(frozen=True)
class Display:
    commission: str
    day: date
    qualifying_participants: int
    craft_commissioned: int
    permissions_verified: bool
    commissioning_and_original_cues_verified: bool
    original_cues: int
    accepted_cues: int
    camera_task_precommitted_and_accepted: bool = False

    def qualifies(self):
        return (bool(self.commission) and self.day.year == YEAR and self.qualifying_participants >= 50
                and self.craft_commissioned >= 50 and self.permissions_verified
                and self.commissioning_and_original_cues_verified and self.original_cues > 0
                and 90 * self.original_cues <= 100 * self.accepted_cues <= 100 * self.original_cues)


@dataclass(frozen=True)
class Carry:
    original_id: str
    day: date
    actual_accepted: bool
    shared_load: bool
    size_beyond_each_individual_approved_capacity: bool


def qualify_programs(programs, service):
    names = [p.program for p in programs]
    if not all(names) or len(names) != len(set(names)) or service not in {"delivery", "inspection"}:
        return ()
    qualified = tuple(p for p in programs if p.qualifies(service))
    accepted = set()
    for a, b in combinations(qualified, 2):
        if a.controlling_operator != b.controlling_operator and (service == "inspection" or a.market != b.market):
            accepted.update((a.program, b.program))
    return tuple(sorted(accepted))


def qualify_displays(events):
    commissions = [e.commission for e in events]
    if not all(commissions) or len(commissions) != len(set(commissions)):
        return ()
    qualified = [e for e in events if e.qualifies()]
    return tuple(qualified) if len(qualified) >= 2 else ()


def qualify_carry(program, scheduled):
    if not program.qualifies("delivery") or len(scheduled) < 10:
        return False
    ids = [item.original_id for item in scheduled]
    if not all(ids) or len(ids) != len(set(ids)):
        return False
    if not all(item.day.year == YEAR for item in scheduled):
        return False
    accepted = sum(item.actual_accepted and item.shared_load
                   and item.size_beyond_each_individual_approved_capacity for item in scheduled)
    return accepted >= 9


def fixture(service, accepted, original, operator="operator-one", market="market-one", name="site-one"):
    start = date(YEAR, 2, 1)
    records = tuple(Assignment(f"job-{i}", start+timedelta(days=i % 90), i < accepted, True, 2)
                    for i in range(original))
    return Program(operator, name, market, start, True, True, service == "delivery", True, records)


def self_test():
    first = fixture("delivery", 180, 200)
    second = fixture("delivery", 180, 200, "operator-two", "market-two", "site-two")
    assert qualify_programs((first, second), "delivery")
    assert not qualify_programs((first, replace(second, market=first.market)), "delivery")
    assert not qualify_programs((first, replace(second, controlling_operator=first.controlling_operator)), "delivery")
    assert not fixture("delivery", 179, 200).qualifies("delivery")
    assert not fixture("inspection", 25, 30).qualifies("inspection")
    inspection = fixture("inspection", 26, 30)
    dates = tuple(replace(item, day=inspection.start+timedelta(days=(i % 3)*30))
                  for i, item in enumerate(inspection.assignments))
    assert replace(inspection, assignments=dates).qualifies("inspection")
    assert not inspection.qualifies("inspection")  # All incumbent fixture jobs occurred in the first block.
    show = Display("original-one", date(YEAR, 3, 1), 50, 50, True, True, 100, 90)
    second_show = replace(show, commission="original-two")
    assert qualify_displays((show, second_show))
    assert not qualify_displays((show, replace(second_show, accepted_cues=89)))
    assert not qualify_displays((show, show))
    carries = tuple(Carry(f"carry-{i}", first.start, i < 9, True, True) for i in range(10))
    assert qualify_carry(first, carries)
    assert not qualify_carry(first, (*carries[:8], replace(carries[8], shared_load=False), carries[9]))


if __name__ == "__main__":
    self_test()
