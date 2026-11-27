"""Score audited fall-service observations without generating individual predictions."""

from dataclasses import dataclass
from itertools import combinations

QUARTERS=(2,4)


@dataclass(frozen=True)
class Monitoring:
    provider: str
    quarter: int
    eligible_distinct_paid_homes: frozenset[str]
    verified_age_occupancy_wake_mobility_and_thirty_covered_days: bool
    verified_response_and_followup_path: bool

    def passed(self):
        return (self.quarter in QUARTERS and len(self.eligible_distinct_paid_homes)>=1000
                and self.verified_age_occupancy_wake_mobility_and_thirty_covered_days
                and self.verified_response_and_followup_path)


def qualifying_pairs(coverage, providers):
    return {(a,b) for a,b in combinations(sorted(providers),2) if all(
        len(coverage[a,q].eligible_distinct_paid_homes | coverage[b,q].eligible_distinct_paid_homes)>=10000
        for q in QUARTERS)}


def monitoring(rows):
    used={}
    for row in rows:
        key=(row.provider,row.quarter)
        if key in used:
            raise ValueError("Provide each provider-quarter original cohort once.")
        used[key]=row
    providers={name for name,q in used if all((name,quarter) in used and used[name,quarter].passed()
                 for quarter in QUARTERS)}
    paid_pairs=qualifying_pairs(used,providers)
    covered={p for pair in paid_pairs for p in pair}
    return {(name,q):used[name,q] for name in covered for q in QUARTERS}


@dataclass(frozen=True)
class Prevention:
    provider: str
    prospective_adjudicated_same_scope_path_actually_used_and_matched: bool
    followup_months: int
    rate_ratio: float
    upper95: float

    def passed(self):
        return (self.prospective_adjudicated_same_scope_path_actually_used_and_matched and self.followup_months>=6
                and 0<self.rate_ratio<=.80 and self.rate_ratio<=self.upper95<1)


@dataclass(frozen=True)
class Warning:
    provider: str
    quarter: int
    qualifying_participant_count: int
    held_out_adjudicated_and_action_opportunity_verified: bool
    opportunities: int
    true_actionable_at_least_one_second_before_loss_of_balance: int
    unnecessary_alerts: int
    covered_hours: float

    def passed(self):
        return (self.qualifying_participant_count>=1000 and self.held_out_adjudicated_and_action_opportunity_verified
                and 0<4*self.opportunities<=5*self.true_actionable_at_least_one_second_before_loss_of_balance<=5*self.opportunities
                and self.covered_hours>0 and 0<=100*self.unnecessary_alerts<=self.covered_hours)


@dataclass(frozen=True)
class Home:
    key: str
    monitoring_provider: str
    support_provider: str
    state: str


@dataclass(frozen=True)
class Field:
    homes: tuple[Home,...]
    common_original_90_days_in_2036: bool
    independent_scope_and_outside_exposure_documentation: bool
    eligible_zone_hours: float
    ready_zone_hours: float
    all_opportunities: int
    spontaneous_opportunities: int
    timely_arrests_without_impact_or_serious_secondary_harm: int
    spontaneous_successes: int
    verified_mobile_catches: bool=False
    wearable_authorized_with_independent_matching_protection: bool=False
    original_eligible_wear_hours_and_adherence_audited: bool=False

    def scope(self, established):
        homes={h.key for h in self.homes}
        valid=all(any(name==h.monitoring_provider and h.key in group.eligible_distinct_paid_homes
                      for (name,q),group in established.items()) for h in self.homes)
        return (len(homes)==len(self.homes)>=5 and len({h.support_provider for h in self.homes})>=2
                and len({h.state for h in self.homes})>=2 and self.common_original_90_days_in_2036
                and self.independent_scope_and_outside_exposure_documentation and valid)

    def interception(self, established):
        all_success=self.timely_arrests_without_impact_or_serious_secondary_harm
        induced=self.all_opportunities-self.spontaneous_opportunities
        return (self.scope(established) and 0<.90*self.eligible_zone_hours<=self.ready_zone_hours<=self.eligible_zone_hours
                and self.all_opportunities>=100 and 10<=self.spontaneous_opportunities<=self.all_opportunities
                and 9*self.all_opportunities<=10*all_success<=10*self.all_opportunities
                and 9*self.spontaneous_opportunities<=10*self.spontaneous_successes<=10*self.spontaneous_opportunities
                and 0<=all_success-self.spontaneous_successes<=induced)


def score(coverage, prevention=(), warnings=(), fields=(), wearable=(), *,
          independently_matched_conventional_prevention=False, verified_postimpact_response_and_conventional_care=False):
    earned=monitoring(coverage)
    names={p for p,q in earned}
    proven=names & {x.provider for x in prevention if x.passed()}
    supported={(w.provider,w.quarter) for w in warnings if w.passed()} & earned.keys()
    warned={p for p in names if all((p,q) in supported for q in QUARTERS)}
    preventive=bool(qualifying_pairs(earned,proven))
    interception=[f for f in fields if f.interception(earned)]
    ordered_conventional=not preventive and independently_matched_conventional_prevention
    return dict(monitoring=bool(earned),prevention=preventive,warning=bool(qualifying_pairs(earned,warned)),
                prevention_plus_warning=bool(qualifying_pairs(earned,proven & warned)),physical_interception=bool(interception),
                mobile_interception=any(f.verified_mobile_catches for f in interception),
                wearable_mitigation=any(f.scope(earned) and f.wearable_authorized_with_independent_matching_protection
                                        and f.original_eligible_wear_hours_and_adherence_audited for f in wearable),
                ordered_conventional=ordered_conventional,
                ordered_postimpact=not preventive and not ordered_conventional and verified_postimpact_response_and_conventional_care)
