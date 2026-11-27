"""Score original offered dry textiles, real useful yields and the two-session cadence."""

from dataclasses import dataclass
from datetime import date
from math import isfinite
from collections import defaultdict

QUARTERS=(2,4)


@dataclass(frozen=True)
class Batch:
    key: str
    household: str
    offered_day: date
    originally_dry_clothing_kg: float
    original_eligible_dry_textile_kg: float
    accepted_dry_textile_kg: float
    minutes_from_physical_arrival_to_acceptance: float | None
    hours_from_original_accepted_intake: float | None
    useful_derived_dry_mass_kg: float
    rejected_residue_and_accounted_loss_kg: float
    total_active_human_minutes: float
    independently_graded_named_ordinary_use_and_on_property_conversion: bool
    admissible_actual_end_destination_and_sample_link: bool
    genuine_two_fiber_blend_class: str | None=None
    original_mass_used_in_accepted_new_textile_kg: float=0

    def offered(self):
        numeric=(self.originally_dry_clothing_kg,self.original_eligible_dry_textile_kg,self.accepted_dry_textile_kg)
        return (all(isfinite(x) for x in numeric) and self.originally_dry_clothing_kg>=.10
                and 0<=self.accepted_dry_textile_kg<=self.original_eligible_dry_textile_kg<=self.originally_dry_clothing_kg)

    def accepted(self):
        return (self.offered() and self.accepted_dry_textile_kg>0
                and self.minutes_from_physical_arrival_to_acceptance is not None
                and 0<=self.minutes_from_physical_arrival_to_acceptance< float("inf"))

    def prompt(self):
        return self.accepted() and self.minutes_from_physical_arrival_to_acceptance<=15

    def passed(self):
        mass=self.accepted_dry_textile_kg
        traced=self.useful_derived_dry_mass_kg+self.rejected_residue_and_accounted_loss_kg
        return (self.accepted() and self.hours_from_original_accepted_intake is not None
                and 0<=self.hours_from_original_accepted_intake<=12
                and 0<=self.total_active_human_minutes<=10
                and self.independently_graded_named_ordinary_use_and_on_property_conversion
                and self.admissible_actual_end_destination_and_sample_link
                and .70*mass<=self.useful_derived_dry_mass_kg<=mass
                and 0<=self.rejected_residue_and_accounted_loss_kg
                and .90*mass<=traced<=mass+1e-12)

    def new_textile(self):
        return (self.passed() and .70*self.original_eligible_dry_textile_kg<=self.original_mass_used_in_accepted_new_textile_kg
                <=self.useful_derived_dry_mass_kg)


def enough(test,records):
    return bool(records) and 10*sum(test(b) for b in records)>=9*len(records)


@dataclass(frozen=True)
class Audit:
    provider: str
    quarter: int
    original_offer_ids: frozenset[str]
    original_offers: tuple[Batch,...]
    independent_representative_paid_offer_stream_and_original_mass_verified: bool
    independently_suitable_residential_containment_and_work_scope: bool
    independent_random_end_use_sample_verified_within_90_days: bool

    def __post_init__(self):
        if len(self.original_offers)!=len(self.original_offer_ids) or {b.key for b in self.original_offers}!=self.original_offer_ids:
            raise ValueError("Retain each original offered batch, including refusals.")
        if any((b.offered_day.year,(b.offered_day.month-1)//3+1)!=(2036,self.quarter) for b in self.original_offers):
            raise ValueError("Record batches in their original calendar quarter.")

    def passed(self,mode):
        offers=self.original_offers
        prompt=[b for b in offers if b.prompt()]
        accepted=[b for b in offers if b.accepted()]
        if (self.quarter not in QUARTERS or len(offers)<200 or not all(b.offered() for b in offers)
                or len({b.household for b in offers})<100 or 2*len(prompt)<len(offers)
                or 2*sum(b.accepted_dry_textile_kg for b in prompt)<sum(b.original_eligible_dry_textile_kg for b in offers)
                or not self.independent_representative_paid_offer_stream_and_original_mass_verified
                or not self.independently_suitable_residential_containment_and_work_scope
                or not self.independent_random_end_use_sample_verified_within_90_days or not enough(Batch.passed,accepted)):
            return False
        if mode=="core":
            return True
        groups={c:[b for b in accepted if b.genuine_two_fiber_blend_class==c] for c in ("woven","knit")}
        if sum(map(len,groups.values()))<50:
            return False
        test=Batch.new_textile if mode=="textile" else Batch.passed
        return all(enough(test,rows) for rows in groups.values())


@dataclass(frozen=True)
class Home:
    key: str
    provider: str
    quarter: int
    distinct_paid_independent_household_verified: bool
    original_offered_sessions: tuple[Batch,...]
    independently_verified_span_at_least_eight_weeks: bool
    independent_link_to_mixed_or_new_textile_scope: frozenset[str]=frozenset()

    def passed(self,mode):
        if not (self.distinct_paid_independent_household_verified and self.independently_verified_span_at_least_eight_weeks
                and len(self.original_offered_sessions)>=2):
            return False
        a,b=self.original_offered_sessions[:2]
        if (a.key==b.key or a.offered_day>b.offered_day or any(
                (s.household,s.offered_day.year,(s.offered_day.month-1)//3+1)!=(self.key,2036,self.quarter) for s in (a,b))):
            return False
        return a.passed() and b.passed() and (mode=="core" or mode in self.independent_link_to_mixed_or_new_textile_scope)


def score(homes,audits,*,independent_occupied_population=None,verified_survey_scope=False,representative_qualified_homes=None,
          matched_offsite_recovery=False,matched_direct_reuse=False):
    if len({(h.key,h.provider,h.quarter) for h in homes})!=len(homes) or len({(a.provider,a.quarter) for a in audits})!=len(audits):
        raise ValueError("Use one original record per home or operator and quarter.")
    modes=("core","mixed","textile")
    counts={}
    for mode in modes:
        verified={(a.provider,a.quarter) for a in audits if a.passed(mode)}
        for q in QUARTERS:
            groups=defaultdict(set)
            for h in homes:
                if h.quarter==q and (h.provider,q) in verified and h.passed(mode):
                    groups[h.provider].add(h.key)
            eligible=[v for v in groups.values() if len(v)>=100]
            counts[mode,q]=len(set().union(*eligible)) if len(eligible)>=2 else 0
    counted={m:all(counts[m,q]>=1000 for q in QUARTERS) for m in modes}
    core=counted["core"]
    reach=(core and verified_survey_scope and bool(independent_occupied_population and independent_occupied_population>0)
           and bool(representative_qualified_homes) and all(
               independent_occupied_population<=100*representative_qualified_homes.get(q,0)
               and representative_qualified_homes[q]<=independent_occupied_population for q in QUARTERS))
    offsite=not core and matched_offsite_recovery
    return dict(core=core,mixed=core and counted["mixed"],textile=core and counted["mixed"] and counted["textile"],
                reach=reach,ordered_offsite=offsite,ordered_reuse=not core and not offsite and matched_direct_reuse)
