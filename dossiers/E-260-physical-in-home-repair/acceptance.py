"""Classify independently verified first-cohort household repair evidence."""

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from itertools import combinations

TRADES = {"plumbing", "appliance", "electrical"}


@dataclass(frozen=True)
class Case:
    original_id: str
    eligible_at: datetime
    confirmed_occupied_and_pre_outage: bool
    execution_day: date | None
    independently_approved_scope_and_parts: bool
    machine_principal_correction: bool
    approved_physical_correction: bool
    human_physical_takeover: bool
    case_specific_human_guidance: bool
    return_to_service_verified: bool
    recheck_day: date | None
    retained_verified: bool
    mains_scope_verified: bool = False
    concealed_isolated_scope: bool = False
    self_propelled_success_and_recovery: bool = False
    full_transit_mm: float = 0
    original_service_clock_met: bool = True

    def passes(self, subtype):
        if (not self.original_id or not self.confirmed_occupied_and_pre_outage
                or not self.execution_day or self.execution_day < self.eligible_at.date()
                or not self.independently_approved_scope_and_parts or not self.approved_physical_correction
                or not self.original_service_clock_met
                or not self.return_to_service_verified or not self.retained_verified
                or not self.recheck_day or self.recheck_day != self.execution_day+timedelta(days=30)):
            return False
        if subtype == "onsite_professional":
            return self.human_physical_takeover and not self.machine_principal_correction
        if not self.machine_principal_correction or self.human_physical_takeover:
            return False
        if subtype == "autonomous":
            return not self.case_specific_human_guidance
        if subtype == "mains":
            return self.mains_scope_verified
        if subtype == "concealed":
            return (self.concealed_isolated_scope and self.self_propelled_success_and_recovery
                    and 0 < self.full_transit_mm <= 50)
        return subtype == "trade"


@dataclass(frozen=True)
class Operator:
    program: str
    effective_operator: str
    trade: str
    start: date
    authorized_paid_and_original_frame_verified: bool
    repairs: tuple[Case, ...]

    def qualifies(self, subtype):
        keys = [r.original_id for r in self.repairs]
        if (not self.program or not self.effective_operator or self.trade not in TRADES
                or not self.authorized_paid_and_original_frame_verified
                or self.start.year != 2036 or (self.start+timedelta(days=89)).year != 2036
                or len(keys) < 30 or not all(keys) or len(set(keys)) != len(keys)
                or subtype not in {"trade","autonomous","mains","concealed","onsite_professional"}
                or subtype == "mains" and self.trade != "electrical"
                or subtype == "concealed" and self.trade != "plumbing"):
            return False
        ordered = sorted(self.repairs, key=lambda r:(r.eligible_at,r.original_id))
        if not all(0 <= (r.eligible_at.date()-self.start).days < 90 for r in ordered):
            return False
        first = ordered[:30]
        worked = [r for r in first if r.execution_day and r.independently_approved_scope_and_parts
                  and (r.human_physical_takeover if subtype == "onsite_professional"
                       else r.machine_principal_correction and not r.human_physical_takeover)]
        working_blocks = {(r.execution_day-self.start).days//30 for r in worked}
        return sum(r.passes(subtype) for r in first) >= 26 and {0,1,2}.issubset(working_blocks)


def pairs(programs, trade, subtype="trade"):
    same_trade = [p for p in programs if p.trade == trade]
    if len({p.program for p in same_trade}) != len(same_trade):
        return ()
    candidates = [p for p in same_trade if p.qualifies(subtype)]
    return tuple((a.program,b.program) for a,b in combinations(candidates,2)
                 if a.effective_operator != b.effective_operator and a.start == b.start
                 and {r.original_id for r in a.repairs}.isdisjoint(r.original_id for r in b.repairs))


def fixture(n, trade="plumbing", accepted=27, guided=True, full_dimension=0, professional=False, mains=False):
    start = date(2036,4,1)
    repairs = []
    for i in range(30):
        day = start+timedelta(days=i*3)
        eligible = datetime(day.year,day.month,day.day,8)
        success = i < accepted
        repairs.append(Case(f"fault-{n}-{i}",eligible,True,day if success else None,True,not professional,success,
                            professional,guided,success,day+timedelta(days=30) if success else None,success,
                            mains,full_dimension>0,full_dimension>0,full_dimension))
    return Operator(f"program-{n}",f"operator-{n}",trade,start,True,tuple(repairs))


def self_test():
    a,b = fixture(1),fixture(2)
    assert pairs((a,b),"plumbing")
    assert not pairs((a,fixture(2,accepted=25)),"plumbing")
    assert not pairs((a,b),"plumbing","autonomous")
    assert pairs((fixture(1,guided=False),fixture(2,guided=False)),"plumbing","autonomous")
    assert not pairs((a,replace(b,effective_operator=a.effective_operator)),"plumbing")
    short_check = tuple(replace(r,recheck_day=r.execution_day+timedelta(days=29))
                        if r.execution_day and i<2 else r for i,r in enumerate(b.repairs))
    assert not pairs((a,replace(b,repairs=short_check)),"plumbing")
    assert pairs((fixture(1,full_dimension=50),fixture(2,full_dimension=50)),"plumbing","concealed")
    assert not pairs((fixture(1,full_dimension=50),fixture(2,full_dimension=50.01)),"plumbing","concealed")
    assert pairs((fixture(3,professional=True),fixture(4,professional=True)),"plumbing","onsite_professional")
    more = replace(a.repairs[-1],original_id="later",eligible_at=a.repairs[-1].eligible_at+timedelta(hours=1),
                   execution_day=a.repairs[-1].eligible_at.date(),approved_physical_correction=True,
                   return_to_service_verified=True,recheck_day=a.repairs[-1].eligible_at.date()+timedelta(days=30),
                   retained_verified=True)
    failing = fixture(5,accepted=25)
    assert not pairs((b,replace(failing,repairs=(*failing.repairs,more))),"plumbing")


if __name__=="__main__":
    self_test()
