"""Score deliberate household requests and original unrelated movements."""

from dataclasses import dataclass, replace
from itertools import combinations

PRODUCTS = ("soap","shampoo")


@dataclass(frozen=True)
class Positive:
    original_id: str
    requested: str
    delivered: str
    seconds_from_intent: float
    approved_dose_receiver_and_actual_output: bool
    assigned_interaction_verified: bool = True

    def passes(self, product):
        return (self.requested==product and self.delivered==product and 0<=self.seconds_from_intent<=2
                and self.approved_dose_receiver_and_actual_output and self.assigned_interaction_verified)


@dataclass(frozen=True)
class Negative:
    original_id: str
    unrelated_movement_independently_observed: bool
    started: bool


@dataclass(frozen=True)
class Cell:
    product: str
    original_and_representation_verified: bool
    positive: tuple[Positive,...]
    negative: tuple[Negative,...]

    def qualifies(self):
        return (self.product in PRODUCTS and self.original_and_representation_verified
                and self.positive and self.negative and unique((*self.positive,*self.negative))
                and 100*sum(x.passes(self.product) for x in self.positive)>=95*len(self.positive)
                and all(x.unrelated_movement_independently_observed for x in self.negative)
                and 100*sum(x.started for x in self.negative)<=len(self.negative))


@dataclass(frozen=True)
class PaidUse:
    id: str
    home: str
    quarter: int
    witnessed_paid_repeat_us_use: bool


@dataclass(frozen=True)
class Supplier:
    name: str
    effective_operator: str
    mode: str
    wet_location_and_access_verified: bool
    basic_use_requires_no_network: bool
    ordinary_refills_and_empty_disable_states_verified: bool
    original_paid_scope_and_two_quarter_survival_verified: bool
    independently_selected_two_channels: bool
    originally_witnessed_uses: tuple[PaidUse,...]
    cells: tuple[Cell,...]

    def qualifies(self, mode):
        if (self.mode!=mode or mode not in ("dual","hybrid") or not self.name or not self.effective_operator
                or not self.wet_location_and_access_verified or not self.basic_use_requires_no_network
                or not self.ordinary_refills_and_empty_disable_states_verified
                or not self.original_paid_scope_and_two_quarter_survival_verified
                or not self.independently_selected_two_channels):
            return False
        uses=[x for x in self.originally_witnessed_uses if x.witnessed_paid_repeat_us_use and x.home]
        quarters={x.quarter for x in uses}
        cells={c.product:c for c in self.cells}
        return (unique(self.originally_witnessed_uses,"id") and len(uses)>=100
                and len({x.home for x in uses})>=25 and len(quarters & {1,2,3,4})>=2
                and set(cells)==set(PRODUCTS) and len(cells)==len(self.cells)
                and all(c.qualifies() for c in self.cells))


def unique(records, field="original_id"):
    keys=[getattr(x,field) for x in records]
    return all(keys) and len(keys)==len(set(keys))


def pairs(suppliers, mode="dual"):
    if not unique(suppliers,"name"):
        return ()
    selected=[supplier for supplier in suppliers if supplier.qualifies(mode)]
    return tuple((a.name,b.name) for a,b in combinations(selected,2)
                 if a.effective_operator!=b.effective_operator
                 and {x.id for x in a.originally_witnessed_uses}.isdisjoint(x.id for x in b.originally_witnessed_uses))


def fixture(name,soap_count=194,shampoo_count=192,soap_false=3,shampoo_false=4,homes=29,mode="dual"):
    cells=tuple(Cell(product,True,tuple(Positive(f"{name}-{product}-positive-{i}",product,
                          product if i<positive else "",1.4,i<positive) for i in range(200)),
                     tuple(Negative(f"{name}-{product}-outside-{i}",True,i<negative) for i in range(600)))
                for product,positive,negative in (("soap",soap_count,soap_false),("shampoo",shampoo_count,shampoo_false)))
    uses=tuple(PaidUse(f"{name}-ordinary-{i}",f"{name}-home-{i%homes}",2+i%2,True) for i in range(112))
    return Supplier(name,name,mode,True,True,True,True,True,uses,cells)


def self_test():
    a,b=fixture("A"),fixture("B",soap_count=190,shampoo_false=6)
    assert pairs((a,b))
    assert not pairs((a,fixture("B",shampoo_count=189)))
    assert not pairs((a,fixture("B",soap_false=7)))
    assert not pairs((a,fixture("B",homes=24)))
    assert not pairs((a,replace(b,basic_use_requires_no_network=False)))
    assert not pairs((a,replace(b,effective_operator=a.effective_operator)))
    cell=b.cells[0]
    late=replace(cell.positive[0],seconds_from_intent=2.01)
    assert not pairs((a,replace(b,cells=(replace(cell,positive=(late,*cell.positive[1:])),b.cells[1]))))
    hybrid=tuple(fixture(n,mode="hybrid") for n in ("C","D"))
    assert pairs(hybrid,"hybrid") and not pairs(hybrid)


if __name__=="__main__":
    self_test()
