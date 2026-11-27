"""Adjudicate sustained stabilization across original covered acute events."""

from dataclasses import dataclass
from math import sqrt

QUARTERS = ("2035-Q4","2036-Q1","2036-Q2","2036-Q3")


def wilson_lower(successes,total):
    if total<=0:
        return 0
    z=1.959963984540054
    r=successes/total
    return (r+z*z/(2*total)-z*sqrt((r*(1-r)+z*z/(4*total))/total))/(1+z*z/total)


@dataclass(frozen=True)
class Episode:
    person: str
    adjudicated_eligible: bool
    potentially_eligible_link_missing: bool
    occurred_in_prescribed_coverage: bool
    verified_physical_action: bool
    initiation_actor: str
    action_before_other_initiation: bool
    lawful_consent_and_capacity: bool
    prior_refusal_honored: bool
    patient_refused: bool
    effect_contribution_adjudicated: bool
    action_and_effect_in_clocks: bool
    sustained_or_stable_handoff: bool
    required_handoff: bool
    clinically_verified_handoff: bool
    complete_by_cutoff: bool

    def passes(self, actor):
        return (self.adjudicated_eligible and not self.potentially_eligible_link_missing
                and self.occurred_in_prescribed_coverage and self.verified_physical_action
                and self.initiation_actor==actor and self.action_before_other_initiation
                and self.lawful_consent_and_capacity and not self.patient_refused and self.prior_refusal_honored
                and self.effect_contribution_adjudicated and self.action_and_effect_in_clocks
                and self.sustained_or_stable_handoff and (not self.required_handoff or self.clinically_verified_handoff)
                and self.complete_by_cutoff)


@dataclass(frozen=True)
class Provider:
    operator: str
    indication: str
    episodes: tuple[Episode, ...]
    delivered_quarters: tuple[str, ...]
    comparative_study_or_accepted_bridge: bool
    adequately_powered_harm_ascertainment: bool
    verified_control_continuity_and_handoff: bool
    independent_original_frame_and_records: bool
    open_general_referrals: bool = False
    census_divisions: tuple[str, ...] = ()

    def clears_field_prerequisites(self):
        if not (self.delivered_quarters==QUARTERS and self.comparative_study_or_accepted_bridge
                and self.adequately_powered_harm_ascertainment and self.verified_control_continuity_and_handoff
                and self.independent_original_frame_and_records):
            return False
        return all(e.prior_refusal_honored and (not e.verified_physical_action or e.lawful_consent_and_capacity)
                   and (not e.patient_refused or not e.verified_physical_action) for e in self.episodes)

def evaluate(providers, actor="machine"):
    def totals(p, adverse):
        original=tuple(e for e in p.episodes if e.occurred_in_prescribed_coverage and
                       (e.adjudicated_eligible or adverse and e.potentially_eligible_link_missing))
        return sum(e.passes(actor) for e in original),len(original)

    people=[e.person for p in providers for e in p.episodes
            if e.occurred_in_prescribed_coverage and (e.adjudicated_eligible or e.potentially_eligible_link_missing)]
    design=(len({p.operator for p in providers})>=2 and len({p.indication for p in providers})==1
            and all(p.clears_field_prerequisites() for p in providers) and len(set(people))==len(people))
    rows=[]
    for adverse in (False,True):
        results=[totals(p,adverse) for p in providers]
        successes,n=map(sum,zip(*results)) if results else (0,0)
        lower=wilson_lower(successes,n)
        passed=(design and n>=30 and successes>=.8*n and lower>.6
                and all(count>=5 and hit>=.6*count for hit,count in results))
        rows.append(dict(adverse_missingness=adverse,providers=len(providers),events=n,sustained_success=successes,
                         success=successes/n if n else 0,wilson_lower=lower,passed=passed,
                         broad_referral=passed and all(p.open_general_referrals for p in providers)
                         and len({d for p in providers for d in p.census_divisions})>=3))
    return tuple(rows)
