"""Replay incident evidence from independent oversight records."""

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from itertools import combinations

TASKS = {"emergency_communication", "approved_supply_delivery", "incident_observation"}
YEAR = 2036


@dataclass(frozen=True)
class Unit:
    id: str
    supplier: str
    ground: bool
    enrolled: bool
    private_owner_verified: bool


@dataclass(frozen=True)
class Incident:
    original_id: str
    first_claim: datetime | None
    day: date
    site: str
    privately_controlled_site: bool
    units: tuple[Unit, ...]
    task: str
    contribution_verified: bool
    task_direction_verified: bool
    location_and_data_authority: bool
    incident_bounded_and_supervised: bool
    ordinary_control_returned: bool
    audit_complete: bool
    residential: bool = False
    resident_permission: bool = False
    joint_roles_verified: bool = False
    external_strict_assurance: bool = False

    def qualifies(self, mode, ground_only=False):
        ids = [u.id for u in self.units]
        if (not self.original_id or self.day.year != YEAR or not self.site
                or not self.privately_controlled_site or not self.units or not all(ids)
                or len(ids) != len(set(ids)) or not all(u.supplier for u in self.units)
                or ground_only and not all(u.ground for u in self.units)
                or self.task not in TASKS or not self.contribution_verified or not self.task_direction_verified
                or not self.location_and_data_authority or not self.incident_bounded_and_supervised
                or not self.ordinary_control_returned or self.residential and not self.resident_permission):
            return False
        if mode in {"private", "owner"}:
            return all(u.ground and u.enrolled and u.private_owner_verified for u in self.units)
        return mode == "dedicated"


@dataclass(frozen=True)
class Program:
    jurisdiction: str
    governing_body: str
    mode: str
    civilian_us: bool
    qualified_program_agreement: bool
    original_register_verified: bool
    independent_oversight_and_public_report: bool
    material_unauthorized_access_or_action: bool
    classification_can_change_with_missing_evidence: bool
    no_standing_access_verified: bool
    incidents: tuple[Incident, ...]

    def qualified(self, rung, ground_only=False):
        ids = [i.original_id for i in self.incidents]
        if (not self.jurisdiction or not self.governing_body or not self.civilian_us
                or not self.qualified_program_agreement or not self.original_register_verified
                or not self.independent_oversight_and_public_report or self.material_unauthorized_access_or_action
                or self.classification_can_change_with_missing_evidence or not all(ids)
                or len(set(ids)) != len(ids) or rung not in {"core", "residential", "multiple", "strict"}):
            return ()
        claimed = sorted((i for i in self.incidents if i.day.year == YEAR and i.first_claim is not None),
                         key=lambda i:(i.first_claim,i.original_id))
        if any(i.first_claim.date() < i.day for i in claimed):
            return ()
        qualifying = tuple(i for i in claimed if i.qualifies(self.mode, ground_only))
        months = {i.day.month for i in qualifying}
        units = {u.id for i in qualifying for u in i.units}
        sites = {i.site for i in qualifying}
        if (len(qualifying) < 30 or len(months) < 6 or len(units) < 10 or len(sites) < 5
                or sum(i.audit_complete for i in claimed[:30]) < 29):
            return ()
        if rung == "core":
            return qualifying
        homes = [i for i in qualifying if i.residential and i.resident_permission]
        if self.mode != "private" or not self.no_standing_access_verified or len(homes) < 5:
            return ()
        if rung == "residential":
            return qualifying
        joint = [i for i in homes if i.joint_roles_verified and len(i.units) >= 2 and i.audit_complete]
        if rung == "multiple":
            return qualifying if joint else ()
        return qualifying if joint and any(i.external_strict_assurance and i.audit_complete for i in qualifying) else ()


def pairs(programs, mode="private", rung="core", ground_only=False):
    candidates = [p for p in programs if p.mode==mode]
    if len({p.jurisdiction for p in candidates}) != len(candidates):
        return ()
    qualified = [(p,p.qualified(rung,ground_only)) for p in candidates]
    return tuple((a.jurisdiction,b.jurisdiction) for (a,x),(b,y) in combinations(qualified,2)
                 if x and y and a.governing_body != b.governing_body
                 and {i.original_id for i in x}.isdisjoint(i.original_id for i in y)
                 and len({u.supplier for i in (*x,*y) for u in i.units}) >= 2)


def fixture(n, count, homes, joint, strict, missing, mode="private"):
    rows = []
    original_total = max(35,count)
    for i in range(original_total):
        eligible = i < count
        day = date(YEAR,1,5)+timedelta(days=i*210//original_total)
        claimed = datetime(day.year,day.month,day.day,16)
        resident = i < homes
        units = [Unit(f"{mode}-{n}-unit-{i % 12}",f"maker-{n % 2}",True,True,mode!="dedicated")]
        if resident and i==0 and joint:
            units.append(Unit(f"{mode}-{n}-unit-20",f"maker-{(n+1)%2}",True,True,mode!="dedicated"))
        rows.append(Incident(f"{mode}-{n}-original-{i}",claimed,day,f"site-{i%8}",True,tuple(units),
                             sorted(TASKS)[i % len(TASKS)],eligible,True,True,True,True,not 9 <= i < 9+missing,
                             resident,resident,len(units)>1,strict and i==0))
    return Program(f"jurisdiction-{n}",f"govern-{n}",mode,True,True,True,True,False,False,True,tuple(rows))


def self_test():
    a,b=(fixture(i,31,6,True,True,1) for i in (1,2))
    assert pairs((a,b),rung="strict")
    assert not pairs((a,fixture(2,29,6,True,True,0)))
    assert not pairs((a,fixture(2,35,6,True,True,2)))
    assert not pairs((a,replace(b,material_unauthorized_access_or_action=True)))
    assert not pairs((a,replace(b,classification_can_change_with_missing_evidence=True)))
    assert not pairs((a,replace(b,governing_body=a.governing_body)))
    assert not pairs((a,fixture(2,31,4,True,True,0)),rung="residential")
    assert not pairs((a,fixture(2,31,6,False,True,0)),rung="multiple")
    assert not pairs((a,fixture(2,31,6,True,False,0)),rung="strict")
    invalid = replace(b.incidents[0], ordinary_control_returned=False)
    assert not pairs((a,replace(b,incidents=(invalid,*b.incidents[1:]))),rung="strict")


if __name__=="__main__":
    self_test()
