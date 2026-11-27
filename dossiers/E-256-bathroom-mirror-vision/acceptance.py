"""Replay independent per-design accuracy, home operations and closed-loop routing."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil, sqrt

YEAR = 2036
FAULTS = frozenset(("degraded_optics", "calibration", "geometry", "occlusion",
                    "incorrect_identity", "incorrect_correction", "absent_consent"))


def wilson_lower(successes, total):
    if total <= 0:
        return 0.0
    z = 1.959963984540054
    p = successes / total
    return (p + z*z/(2*total) - z*sqrt((p*(1-p) + z*z/(4*total))/total))/(1+z*z/total)


@dataclass(frozen=True)
class Validation:
    """Columns of each reference row are first referral, first clear and invalid."""

    positive: tuple[int, int, int]
    negative: tuple[int, int, int]
    ref_missing: tuple[int, int, int]
    independent_sample: bool = True
    masked_reference: bool = True
    scope_prespecified: bool = True
    threshold_coverage: bool = True

    def metrics(self):
        pos, neg, missing = self.positive, self.negative, self.ref_missing
        total = sum(pos) + sum(neg) + sum(missing)
        if not total or any(n < 0 for n in (*pos, *neg, *missing)):
            raise ValueError("Validation requires original nonnegative encounter counts")
        sensitivity_total = sum(pos)+missing[1]+missing[2]
        specificity_total = sum(neg)+missing[0]+missing[2]
        return dict(original_total=total, decisive_first=(total-pos[2]-neg[2]-missing[2])/total,
                    sensitivity=pos[0]/sensitivity_total if sensitivity_total else 0,
                    sensitivity_lower=wilson_lower(pos[0],sensitivity_total),
                    specificity=neg[1]/specificity_total if specificity_total else 0,
                    specificity_lower=wilson_lower(neg[1],specificity_total))

    def passes(self):
        m = self.metrics()
        return (self.independent_sample and self.masked_reference and self.scope_prespecified
                and self.threshold_coverage and m["decisive_first"]>=.90 and m["sensitivity"]>=.90
                and m["specificity"]>=.85 and m["sensitivity_lower"]>=.80 and m["specificity_lower"]>=.75)


@dataclass(frozen=True)
class Attempt:
    identifier: str
    minutes: float
    valid: bool
    unaided: bool = True
    allowed: bool = True

    def passed(self, minutes_limit):
        return self.valid and self.unaided and self.allowed and 0 <= self.minutes <= minutes_limit


@dataclass(frozen=True)
class Route:
    identifier: str
    days_to_actionable: int
    days_to_bookable: int
    documentation: bool = True
    consent: bool = True
    accepted: bool = False
    assessment_completed: bool = False

    def passed(self):
        return (self.documentation and self.consent and 0 <= self.days_to_actionable <= 7
                and self.days_to_actionable <= self.days_to_bookable <= 30)


@dataclass(frozen=True)
class Home:
    identifier: str
    sessions: tuple[date, ...]
    paid_occupied_us: bool = True

    def passed(self, blocks):
        return self.paid_occupied_us and all(any(start <= day < end for day in self.sessions) for start,end in blocks)


@dataclass(frozen=True)
class Offering:
    operator: str
    scope: str
    validated: Validation
    homes: tuple[Home, ...]
    first_attempts: tuple[Attempt, ...]
    first_routes: tuple[Route, ...]
    fault_checks: frozenset[str]
    privacy_cleared: bool = True
    authorized_scope: bool = True
    continuous_mirror: bool = True
    declared_time: float = 10
    records_complete: bool = True
    separate_routing_sample: bool = True

    def passed(self, scope, blocks):
        attempts, routes = self.first_attempts, self.first_routes
        counted_homes = tuple(h.identifier for h in self.homes if h.passed(blocks))
        return bool(counted_homes and self.scope == scope and self.validated.passes()
                    and self.privacy_cleared and self.authorized_scope and self.records_complete
                    and self.separate_routing_sample and (scope != "mirror" or self.continuous_mirror)
                    and 0 < self.declared_time <= 10 and FAULTS <= self.fault_checks
                    and len(attempts)>=20 and len({a.identifier for a in attempts})==len(attempts)
                    and len(routes)>=30 and len({r.identifier for r in routes})==len(routes)
                    and sum(a.passed(self.declared_time) for a in attempts)>=ceil(.90*len(attempts))
                    and sum(r.passed() for r in routes)>=ceil(.90*len(routes)))



def qualifying_offerings(offers, scope, start):
    blocks=tuple((start+timedelta(days=i*30),start+timedelta(days=(i+1)*30)) for i in range(3))
    if start.year != YEAR or (blocks[-1][1]-timedelta(days=1)).year != YEAR:
        return ()
    ids=[home.identifier for offer in offers for home in offer.homes]
    if len(ids)!=len(set(ids)):
        return ()
    passing=tuple(offer for offer in offers if offer.passed(scope,blocks))
    operators={p.operator for p in passing}
    eligible_homes=sum(h.passed(blocks) for o in passing for h in o.homes)
    return passing if len(operators)>=2 and eligible_homes>=5 else ()


def synthetic(operator, scope, validation, homes, timely, routes):
    dates=(date(YEAR,9,6),date(YEAR,10,6),date(YEAR,11,6))
    people=tuple(Home(f"{operator}-home-{n}", dates) for n in range(homes))
    attempts=tuple(Attempt(f"{operator}-first-{n}", 7 if n<timely else 12, n<timely) for n in range(20))
    routing=tuple(Route(f"{operator}-route-{n}", 4, 24 if n<routes else 31, accepted=n<routes-3,
                        assessment_completed=n<routes-9) for n in range(30))
    return Offering(operator,scope,validation,people,attempts,routing,FAULTS,continuous_mirror=scope=="mirror")
