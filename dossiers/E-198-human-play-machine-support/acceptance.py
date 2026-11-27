"""Audit unchanged human sporting roles and actual paired use at original competitions."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

SPORTS = {"tennis", "baseball", "football", "basketball"}
TIERS = {"professional", "ncaa", "ordinary_adult"}
CELLS = {(s,t) for s in SPORTS for t in TIERS}
PERIODS = {1,2}


@dataclass(frozen=True)
class OriginalFixture:
    original_id: str
    sport: str
    tier: str
    operator: str
    venue: str
    period: int
    baseline_scheduled_exposure: Fraction
    legitimate_original_played_exposure: Fraction
    verified_human_played_exposure: Fraction
    verified_sanctioned_nonhuman_exposure: Fraction
    original_coaching_observed_and_applied: bool
    material_machine_call_used_in_live_competition: bool
    both_parties_offered_comparable_lawful_terms: bool
    actual_independent_staffed_and_narrow_digital_use: bool = False


@dataclass(frozen=True)
class CellReview:
    human_players_reserved_under_enforced_primary_rules: bool
    separate_physical_control_and_role_evidence: bool
    representative_original_2034_35_leagues_schedules_and_successors_verified: bool
    recorded_independent_operators_and_safe_use_scope: bool


def valid_fixture(row):
    if (not row.original_id or not row.operator or not row.venue or row.period not in PERIODS
            or (row.sport,row.tier) not in CELLS or row.baseline_scheduled_exposure<=0
            or not 0<=row.verified_human_played_exposure+row.verified_sanctioned_nonhuman_exposure
            <=row.legitimate_original_played_exposure
            or min(row.verified_human_played_exposure,row.verified_sanctioned_nonhuman_exposure)<0):
        raise ValueError("Reconcile original fixtures and exclusive player exposure units.")
    if not row.legitimate_original_played_exposure and (
        row.original_coaching_observed_and_applied or row.material_machine_call_used_in_live_competition
        or row.actual_independent_staffed_and_narrow_digital_use
    ):
        raise ValueError("Cancelled fixtures stay in scope without awarded service.")


def cell_score(rows, review):
    played = sum(r.legitimate_original_played_exposure for r in rows)
    scheduled = sum(r.baseline_scheduled_exposure for r in rows)
    human = sum(r.verified_human_played_exposure for r in rows)
    autonomous = sum(r.verified_sanctioned_nonhuman_exposure for r in rows)
    operators = Counter(r.operator for r in rows)
    venues = Counter(r.venue for r in rows)
    evidence = (review is not None and len(rows)>=100 and
                sum(n>=30 for n in operators.values())>=2 and len(venues)>=8 and min(venues.values(),default=0)>=5
                and {r.period for r in rows}==PERIODS and review.separate_physical_control_and_role_evidence
                and review.representative_original_2034_35_leagues_schedules_and_successors_verified
                and review.recorded_independent_operators_and_safe_use_scope)
    human_pass = bool(evidence and 4*played>=3*scheduled and 200*human>=199*played
                      and review.human_players_reserved_under_enforced_primary_rules)
    regular = len(rows)
    coach = sum(r.original_coaching_observed_and_applied for r in rows)
    calls = sum(r.material_machine_call_used_in_live_competition for r in rows)
    joined = sum(r.original_coaching_observed_and_applied and r.material_machine_call_used_in_live_competition for r in rows)
    equivalent = sum(r.original_coaching_observed_and_applied and r.material_machine_call_used_in_live_competition
                     and r.both_parties_offered_comparable_lawful_terms for r in rows)
    staffed = sum(r.actual_independent_staffed_and_narrow_digital_use for r in rows)
    return dict(original_fixtures=regular,baseline_scheduled_exposure=scheduled,actual_exposure=played,verified_human=human,
                resolved_frame=evidence,human_primary=human_pass,
                sanctioned_substitution=bool(evidence and played and 20*autonomous>=played
                    and {r.period for r in rows if r.verified_sanctioned_nonhuman_exposure>0}==PERIODS),
                coach=bool(evidence and 5*coach>=regular),calls=bool(evidence and 5*calls>=regular),
                joint=bool(evidence and 5*joined>=regular),half_joint=bool(evidence and 2*equivalent>=regular),
                narrow_hybrid=bool(evidence and 5*staffed>=regular))


@dataclass(frozen=True)
class SeparateCircuit:
    independent_id: str
    standings_dates_2035: frozenset[str]
    standings_dates_2036: frozenset[str]
    eligible_prior_team_ids: frozenset[str]
    eligible_returned_team_ids: frozenset[str]
    paid_admissions_by_year: tuple[int,int]
    independently_verified_us_viewer_hours_by_year: tuple[int,int]
    public_or_commercial_operation_and_autonomous_scoring_verified: bool

    def qualifies(self):
        audience = zip(self.paid_admissions_by_year,self.independently_verified_us_viewer_hours_by_year)
        return (self.public_or_commercial_operation_and_autonomous_scoring_verified
                and len(self.standings_dates_2035)>=6 and len(self.standings_dates_2036)>=6
                and len(self.paid_admissions_by_year)==len(self.independently_verified_us_viewer_hours_by_year)==2
                and bool(self.eligible_prior_team_ids) and self.eligible_returned_team_ids<=self.eligible_prior_team_ids
                and 2*len(self.eligible_returned_team_ids)>=len(self.eligible_prior_team_ids)
                and all(total>=1000 or hours>=10000 for total,hours in audience))


def evaluate(fixtures, *, expected_original_counts, cell_reviews, frozen_main_sports, frozen_main_tiers,
             independent_separate_robot_circuits=()):
    rows = list(fixtures)
    if (len({r.original_id for r in rows})!=len(rows) or not frozen_main_sports<=SPORTS or len(frozen_main_sports)!=3
            or not frozen_main_tiers<=TIERS or len(frozen_main_tiers)!=2):
        raise ValueError("Use unique original fixtures and the prespecified combination of three sports and two tiers.")
    for row in rows:
        valid_fixture(row)
    original=Counter((r.sport,r.tier,r.operator,r.venue,r.period) for r in rows)
    if original!=expected_original_counts:
        raise ValueError("Missing or unrecognized original fixture exposure.")
    grades={c:cell_score([r for r in rows if (r.sport,r.tier)==c],cell_reviews.get(c)) for c in sorted(CELLS)}
    preregistered = [(s,t) for s in frozen_main_sports for t in frozen_main_tiers]
    human=all(x["human_primary"] for x in grades.values())
    both=human and all(grades[c]["joint"] for c in preregistered)
    robots=list(independent_separate_robot_circuits)
    if len({r.independent_id for r in robots})!=len(robots) or any(not r.independent_id for r in robots):
        raise ValueError("Deduplicate independent robot competitions.")
    return dict(cells=grades,human_primary=human,coach_only_gate=human and all(grades[c]["coach"] for c in preregistered),
                officiating_only_gate=human and all(grades[c]["calls"] for c in preregistered),
                same_fixture=both,half_in_all_twelve=human and all(x["half_joint"] for x in grades.values()),
                separate_robot_standings=human and sum(r.qualifies() for r in robots)>=2,
                mainstream_material_substitution=any(x["sanctioned_substitution"] for x in grades.values()),
                ordered_hybrid=human and not both and all(grades[c]["narrow_hybrid"] for c in preregistered))
