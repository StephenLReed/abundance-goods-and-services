"""Score independently verified dressing outcomes and optional support evidence."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import combinations


@dataclass(frozen=True)
class Job:
    original_id: str
    day: date
    assent: str
    scope_verified_and_resident_ready: bool
    upper_garment_and_fit_verified: bool
    timely_comfortable_and_safe_end_posture: bool
    stop_and_disengagement_verified: bool
    machine_did_physical_work: bool
    human_takeover: bool
    lower_garment_and_agreed_closures_verified: bool = False
    approved_active_support_during_actual_handling: bool = False
    same_moving_machine_observed: bool = False

    def accepted(self,mode,level):
        if (self.assent!="continued" or not self.scope_verified_and_resident_ready
                or not self.upper_garment_and_fit_verified or not self.timely_comfortable_and_safe_end_posture
                or not self.stop_and_disengagement_verified
                or mode=="machine" and (not self.machine_did_physical_work or self.human_takeover)):
            return False
        if level=="outfit":
            return self.lower_garment_and_agreed_closures_verified
        if level=="active":
            return self.approved_active_support_during_actual_handling
        if level=="integrated":
            return self.approved_active_support_during_actual_handling and self.same_moving_machine_observed
        return level=="core"


@dataclass(frozen=True)
class Home:
    name: str
    effective_owner: str
    independent_supplier: str
    start: date
    documented_balance_accommodation_and_paid_occupied_us_use: bool
    scope_schedule_safety_and_original_records_verified: bool
    active_support_envelope_and_heldout_fault_safe: bool
    jobs: tuple[Job,...]
    mode: str = "machine"

    def qualifies(self,mode,level):
        original=self.jobs[:20]
        end=self.start+timedelta(days=89)
        if (not self.name or not self.effective_owner or not self.independent_supplier or self.mode!=mode
                or not self.documented_balance_accommodation_and_paid_occupied_us_use
                or not self.scope_schedule_safety_and_original_records_verified
                or self.start.year!=2036 or end.year!=2036 or len(original)!=20 or not unique(self.jobs)
                or not all(self.start<=x.day<=end for x in self.jobs)
                or level in {"active","integrated"} and not self.active_support_envelope_and_heldout_fault_safe):
            return False
        success=[x for x in original if x.accepted(mode,level)]
        return len(success)>=18 and len({(x.day-self.start).days//30 for x in success})==3

    def first_outcomes(self,mode="machine",level="core"):
        original=self.jobs[:20]
        return dict(original=len(original),accepted=sum(x.accepted(mode,level) for x in original),
                    withdrew_before=sum(x.assent=="prior_withdrawal" for x in original),
                    withdrew_during=sum(x.assent=="during_withdrawal" for x in original),
                    continued_assent=sum(x.assent=="continued" for x in original))


@dataclass(frozen=True)
class FallOpportunity:
    original_id: str
    spontaneous: bool
    authorized_safeguarded_clinical_or_surrogate: bool
    original_classification_independently_verified: bool
    detected_supported_and_arrested_before_impact: bool
    serious_secondary_injury: bool
    linked_to_same_qualified_standing_design: bool = True


def unique(records):
    ids=[x.original_id for x in records]
    return all(ids) and len(ids)==len(set(ids))


def cohorts(homes,mode="machine",level="core"):
    if len({h.name for h in homes})!=len(homes) or mode not in {"machine","adaptive","staffed"}:
        return ()
    eligible=[x for x in homes if x.qualifies(mode,level)]
    return tuple(p for p in combinations(eligible,5) if len({h.start for h in p})==1
                 and len({h.effective_owner for h in p})==5 and len({h.independent_supplier for h in p})>=2
                 and unique(tuple(j for h in p for j in h.jobs)))


def fall_evidence(opportunities):
    if (len(opportunities)<100 or not unique(opportunities)
            or not all(x.original_classification_independently_verified and not x.serious_secondary_injury
                       and x.linked_to_same_qualified_standing_design
                       and (x.spontaneous or x.authorized_safeguarded_clinical_or_surrogate) for x in opportunities)):
        return False
    strata=([x for x in opportunities if x.spontaneous],[x for x in opportunities if not x.spontaneous])
    return len(strata[0])>=10 and all(items and 10*sum(x.detected_supported_and_arrested_before_impact for x in items)
                                        >=9*len(items) for items in strata)


def fixture(name,good=19,active=False,integrated=False,outfit=False,mode="machine"):
    start=date(2036,4,1)
    records=tuple(Job(f"{name}-{i}",start+timedelta(days=i*4),"continued",True,True,i<good,True,mode=="machine",
                      False,outfit,active,integrated) for i in range(20))
    return Home(str(name),f"owner-{name}",f"supplier-{name%2}",start,True,True,active,records,mode)


def self_test():
    homes=tuple(fixture(i,active=True,integrated=True,outfit=True) for i in range(5))
    assert cohorts(homes,level="integrated") and cohorts(homes,level="outfit")
    assert not cohorts((*homes[:-1],fixture(4,good=17)))
    assert not cohorts((*homes[:-1],replace(homes[-1],active_support_envelope_and_heldout_fault_safe=False)),level="active")
    a=fixture(0,good=18)
    changed=replace(a.jobs[0],assent="prior_withdrawal")
    withdrawn=replace(a,jobs=(changed,*a.jobs[1:]))
    assert not withdrawn.qualifies("machine","core") and withdrawn.first_outcomes()["original"]==20
    field=[FallOpportunity(str(i),i<10,i>=10,True,True,False) for i in range(100)]
    assert fall_evidence(field)
    assert not fall_evidence([*field[:-1],replace(field[-1],linked_to_same_qualified_standing_design=False)])
    field[:2]=[replace(x,detected_supported_and_arrested_before_impact=False) for x in field[:2]]
    assert not fall_evidence(field)


if __name__=="__main__":
    self_test()
