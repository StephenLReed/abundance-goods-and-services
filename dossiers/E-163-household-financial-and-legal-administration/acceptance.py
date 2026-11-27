"""Score linked household receipt populations and independent first-order audits."""

from collections import Counter
from dataclasses import dataclass, replace

CLASSES = {"routine": ("bill", "routine_other"), "consequential": ("filing", "second_matter")}


@dataclass(frozen=True)
class Order:
    matter: str
    kind: str
    accepted_and_reconciled: bool
    authority_verified: bool
    first_completion_and_deadline: bool
    system_coordinated: bool
    standing_without_new_approval: bool = False


def qualifies_household(orders, family, standing=False, require_system=True):
    if family not in CLASSES or standing and family != "routine":
        return False
    ids = [o.matter for o in orders]
    if not all(ids) or len(ids) != len(set(ids)):
        return False
    accepted = Counter(o.kind for o in orders if o.accepted_and_reconciled and o.authority_verified
                       and o.first_completion_and_deadline and (o.system_coordinated or not require_system)
                       and (o.standing_without_new_approval or not standing))
    first, second = CLASSES[family]
    return accepted[first] >= (2 if family == "routine" else 1) and accepted[second] >= 1


@dataclass(frozen=True)
class Audit:
    provider: str
    effective_operator: str
    family: str
    first_class: tuple[int, int]
    second_class: tuple[int, int]
    material_unauthorized_release: bool
    independently_verified_sample: bool

    def valid(self):
        groups = (self.first_class,self.second_class)
        return (self.family in CLASSES and bool(self.provider) and bool(self.effective_operator)
                and self.independently_verified_sample and not self.material_unauthorized_release
                and sum(n for n,_ in groups)>=200
                and all(n>=40 and n>=correct and 100*correct>=95*n for n,correct in groups))


@dataclass(frozen=True)
class Cell:
    """Count mutually exclusive household identities with like eligible receipts."""
    partition_id: str
    state: str
    households: int
    routine_by: frozenset[str]
    consequential_by: frozenset[str]
    standing_by: frozenset[str]


@dataclass(frozen=True)
class ReservedAct:
    original_act: str
    qualified_joint_partition: str
    effective_named_forum_authority: bool
    reserved_act_accepted_by_forum: bool
    remedy_and_responsibility_verified: bool
    performed_independently_of_human_representative: bool

    def valid(self, joined):
        return (bool(self.original_act) and self.qualified_joint_partition in joined
                and self.effective_named_forum_authority and self.reserved_act_accepted_by_forum
                and self.remedy_and_responsibility_verified and self.performed_independently_of_human_representative)


@dataclass(frozen=True)
class Quarter:
    number: int
    us_occupied: int
    signed_population_and_distinctness: bool
    audits: tuple[Audit,...]
    cells: tuple[Cell,...]
    independent_reserved_acts: tuple[ReservedAct,...] = ()
    year: int = 2036

    def measures(self):
        keys = [(a.provider,a.family) for a in self.audits]
        ids = [c.partition_id for c in self.cells]
        result = {key:(False,0) for key in ("routine","consequential","joint","one_percent","standing","advocacy")}
        if (self.year != 2036 or self.number not in (2,4) or self.us_occupied<10000 or not self.signed_population_and_distinctness
                or not all(ids) or len(ids)!=len(set(ids)) or len(keys)!=len(set(keys))
                or sum(c.households for c in self.cells)>self.us_occupied
                or any(c.households<1 or not c.state or not c.standing_by<=c.routine_by for c in self.cells)):
            return result
        providers = {kind:{a.provider:a.effective_operator for a in self.audits if a.family==kind and a.valid()}
                     for kind in CLASSES}
        claims = ("routine","consequential","joint","standing")
        evidence = {key:Counter() for key in (*claims,"joint_routine","joint_consequential")}
        states = {key:set() for key in claims}
        totals = Counter()
        joint_partitions = set()
        for c in self.cells:
            routine = {providers["routine"][p] for p in c.routine_by if p in providers["routine"]}
            consequential = {providers["consequential"][p] for p in c.consequential_by
                             if p in providers["consequential"]}
            mandate = {providers["routine"][p] for p in c.standing_by if p in providers["routine"]}
            for key,names in (("routine",routine),("consequential",consequential),
                              ("joint",routine | consequential if routine and consequential else set()),
                              ("standing",mandate)):
                if names:
                    totals[key]+=c.households
                    states[key].add(c.state)
                    for operator in names:
                        evidence[key][operator]+=c.households
                    if key=="joint":
                        joint_partitions.add(c.partition_id)
                        for family,entries in (("routine",routine),("consequential",consequential)):
                            for operator in entries:
                                evidence[f"joint_{family}"][operator]+=c.households
        for key in claims:
            scope=(f"joint_{family}" for family in CLASSES) if key=="joint" else (key,)
            per_provider=all(sum(n>=1000 for n in evidence[name].values())>=2 for name in scope)
            valid=totals[key]>=10000 and len(states[key])>=2 and per_provider
            result[key]=(valid,totals[key])
        joint,count=result["joint"]
        result["one_percent"]=(joint and count*100>=self.us_occupied,count)
        result["advocacy"]=(joint and any(a.valid(joint_partitions) for a in self.independent_reserved_acts),count)
        return result


def sustained(quarters):
    if sorted(q.number for q in quarters)!=[2,4]:
        return {}
    q2,q4=(q.measures() for q in sorted(quarters,key=lambda q:q.number))
    return {name:q2[name][0] and q4[name][0] for name in q2}


def fixture(quarter, routine, consequential, joint, standing, audit_other=97, advocacy=False,
            population=146_000_000):
    audits=tuple(Audit(p,p,f,(100,98),(100,audit_other if f=="consequential" and p=="B" else 98),False,True)
                 for f in CLASSES for p in ("A","B"))
    cells=[]
    splits=((joint,frozenset(("routine","consequential"))),(routine-joint,frozenset(("routine",))),
            (consequential-joint,frozenset(("consequential",))))
    remaining=[standing//2,standing-standing//2]
    for count,families in splits:
        for i,provider in enumerate(("A","B")):
            quantity=count//2 if i==0 else count-count//2
            status={f:frozenset((provider,)) if f in families else frozenset() for f in CLASSES}
            mandate=min(quantity,remaining[i]) if status["routine"] else 0
            if mandate:
                cells.append(Cell(f"{quarter}-{len(cells)}",("TX","IL")[i],mandate,
                                  status["routine"],status["consequential"],status["routine"]))
                quantity-=mandate
                remaining[i]-=mandate
            if quantity:
                cells.append(Cell(f"{quarter}-{len(cells)}",("TX","IL")[i],quantity,
                                  status["routine"],status["consequential"],frozenset()))
    acts = (ReservedAct(f"reserved-{quarter}",cells[0].partition_id,True,True,True,True),) if advocacy and joint else ()
    return Quarter(quarter,population,True,audits,tuple(cells),acts)


def self_test():
    bills=tuple(Order(str(i),kind,True,True,True,True,True)
                for i,kind in enumerate(("bill","bill","routine_other")))
    assert qualifies_household(bills,"routine",standing=True)
    assert not qualifies_household((bills[0],bills[0],bills[2]),"routine")
    assert not qualifies_household((*bills[:2],replace(bills[-1],accepted_and_reconciled=False)),"routine")
    assert not qualifies_household((*bills[:2],replace(bills[-1],system_coordinated=False)),"routine")
    first=fixture(2,25000,20000,11000,18000)
    last=fixture(4,27000,21000,10000,18000)
    assert sustained((first,last))["joint"]
    assert not sustained((first,last))["one_percent"]
    lawful=fixture(2,25000,20000,11000,18000,advocacy=True)
    assert lawful.measures()["advocacy"][0]
    out_of_scope=replace(lawful.independent_reserved_acts[0],qualified_joint_partition="missing")
    assert not replace(lawful,independent_reserved_acts=(out_of_scope,)).measures()["advocacy"][0]
    assert not sustained((first,fixture(4,27000,21000,10000,18000,audit_other=94)))["consequential"]
    assert sustained((first,fixture(4,27000,21000,9999,18000)))["consequential"]
    assert not sustained((first,fixture(4,27000,21000,9999,18000)))["joint"]
    one_state=replace(last,cells=tuple(replace(c,state="TX") for c in last.cells))
    assert not sustained((first,one_state))["routine"]
    one_owner=replace(last,audits=tuple(replace(a,effective_operator="same") for a in last.audits))
    assert not sustained((first,one_owner))["routine"]
    unauthorized=replace(last,audits=tuple(replace(a,material_unauthorized_release=True)
                                           if a.provider=="B" else a for a in last.audits))
    assert not sustained((first,unauthorized))["routine"]


if __name__=="__main__":
    self_test()
