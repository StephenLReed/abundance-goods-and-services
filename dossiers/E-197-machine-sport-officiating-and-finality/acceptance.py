"""Audit original event geometry, binding sporting authority and distinct dispute evidence."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction

SUBCLASSES = {
    "tennis": frozenset({"lines_and_service_ball"}),
    "baseball": frozenset({"eligible_taken_pitch"}),
    "football": frozenset({"goal_line", "touchline"}),
    "basketball": frozenset({"last_touch", "clock_release"}),
}
BLOCKS = {1,2}


@dataclass(frozen=True)
class Venue:
    site: str
    circuit: str
    signed_effective_scope_and_logs_in_both_blocks: bool


@dataclass(frozen=True)
class OriginalMatch:
    match_id: str
    site: str
    block: int
    ordinary_full_game_reference_independently_audited: bool


@dataclass(frozen=True)
class Cell:
    circuit: str
    block: int
    subclass: str
    original_opportunities: int
    timely_machine_rulings: int
    independently_resolvable: int
    correct_machine_rulings_among_resolvable: int
    original_close_or_occluded: int
    resolvable_close_or_occluded: int
    correct_among_resolvable_close_or_occluded: int
    timely_binding_without_merits_override: int

    def qualifies(self):
        n, r, k = self.original_opportunities,self.independently_resolvable,self.original_close_or_occluded
        if (not 0<=self.timely_binding_without_merits_override<=self.timely_machine_rulings<=n
                or not 0<=self.correct_machine_rulings_among_resolvable<=r<=n or not 0<=k<=n
                or not 0<=self.correct_among_resolvable_close_or_occluded<=self.resolvable_close_or_occluded<=min(k,r)):
            raise ValueError("Reconcile original opportunities, independent references and actual binding results.")
        return (n>0 and k>0 and self.timely_machine_rulings*100>=99*n
                and 100*r>=95*n and self.correct_machine_rulings_among_resolvable*100>=99*r
                and self.resolvable_close_or_occluded*100>=90*k
                and self.correct_among_resolvable_close_or_occluded*100>=95*self.resolvable_close_or_occluded
                and self.timely_binding_without_merits_override*100>=95*n)


@dataclass(frozen=True)
class VenueResults:
    site: str
    block: int
    subclass: str
    original_opportunities: int
    timely_binding_without_merits_override: int


def geometric(sport, sites, games, results, site_results, *, independently_frozen_ordinary_scope_and_source_ledger,
              infrequent_subclasses):
    subclasses = SUBCLASSES[sport]
    venues,matches,cells,local=map(list,(sites,games,results,site_results))
    by_site = {v.site:v for v in venues}
    circuits = {v.circuit for v in venues}
    actual_cells = {(c.circuit,c.block,c.subclass):c for c in cells}
    local_keys = {(c.site,c.block,c.subclass) for c in local}
    match_counts = Counter((by_site[m.site].circuit,m.block) for m in matches if m.site in by_site)
    if (len(venues)!=len(by_site) or len(matches)!=len({m.match_id for m in matches})
            or len(actual_cells)!=len(cells) or len(local_keys)!=len(local)
            or any(not v.site or not v.circuit for v in venues)
            or any(not m.match_id or m.site not in by_site or m.block not in BLOCKS for m in matches)
            or set(infrequent_subclasses)-subclasses
            or any(not 0<=r.timely_binding_without_merits_override<=r.original_opportunities for r in local)):
        raise ValueError("Reconcile original sport, match, venue and authority ledgers.")
    if (not independently_frozen_ordinary_scope_and_source_ledger or len(venues)<12 or len(circuits)<2
            or any(sum(v.circuit==c for v in venues)<5 for c in circuits)
            or set(match_counts)!={(c,b) for c in circuits for b in BLOCKS}
            or any(sum(match_counts[c,b] for b in BLOCKS)<200 for c in circuits)
            or {m.site for m in matches}!=by_site.keys()
            or not all(m.ordinary_full_game_reference_independently_audited for m in matches)
            or not all(v.signed_effective_scope_and_logs_in_both_blocks for v in venues)):
        return False
    if (set(actual_cells)!={(c,b,x) for c in circuits for b in BLOCKS for x in subclasses}
            or local_keys!={(v.site,b,x) for v in venues for b in BLOCKS for x in subclasses}
            or not all(c.qualifies() for c in cells)):
        return False
    for key, data in actual_cells.items():
        site_scope = [r for r in local if (by_site[r.site].circuit,r.block,r.subclass)==key]
        if (sum(r.original_opportunities for r in site_scope)!=data.original_opportunities
                or sum(r.timely_binding_without_merits_override for r in site_scope)!=data.timely_binding_without_merits_override):
            raise ValueError("Circuit exposure and authority must sum to exact original venue records.")
    for venue in venues:
        for subclass in subclasses:
            sample = [r for r in local if r.site==venue.site and r.subclass==subclass]
            n = sum(r.original_opportunities for r in sample)
            passed = sum(r.timely_binding_without_merits_override for r in sample)
            if not n or passed*10<n*9:
                return False
    return all(sum(c.independently_resolvable for c in cells if c.subclass==x)>=300 for x in infrequent_subclasses)


@dataclass(frozen=True)
class RuleJudgment:
    original_candidates: int
    independently_resolvable: int
    material_true_outcomes: int
    timely_machine: int
    panel_agreeing: int
    material_machine_positives: int
    material_correct_positives: int
    timely_binding: int
    masked_original_whole_game_and_four_of_five_panel_verified: bool

    def qualifies(self):
        n, r = self.original_candidates,self.independently_resolvable
        p, m, true = self.material_correct_positives,self.material_machine_positives,self.material_true_outcomes
        if (not 0<=self.panel_agreeing<=r<=n or not 0<=p<=min(m,true)<=r or not max(m,true)<=r
                or not 0<=self.timely_binding<=self.timely_machine<=n):
            raise ValueError("Reconcile original calls, material non-calls and independent panel outcomes.")
        return (self.masked_original_whole_game_and_four_of_five_panel_verified and n>0 and p>0
                and r*10>=n*9 and self.timely_machine*100>=95*n and self.timely_binding*100>=95*n
                and self.panel_agreeing*100>=95*r and p*10>=m*9 and p*10>=true*9)


@dataclass(frozen=True)
class DisputeReview:
    all_original_games: int
    independently_equivalent_games: Fraction
    known_disputed_games: int
    originals_missing_verified_observation: int
    clustered_one_sided_upper_95_worst_case: Fraction
    matched_independent_observers_and_original_logs: bool

    def qualifies(self):
        n = self.all_original_games
        disputed = self.known_disputed_games+self.originals_missing_verified_observation
        if (not 0<=self.known_disputed_games<=disputed<=n or self.originals_missing_verified_observation<0
                or not 0<=self.independently_equivalent_games<=n):
            raise ValueError("Disputes and missing material must remain on the original game frame.")
        return (self.matched_independent_observers_and_original_logs and self.independently_equivalent_games>=300
                and Fraction(disputed,n)<=self.clustered_one_sided_upper_95_worst_case<Fraction(1,100))


def evaluate(geometric_results, *, discretionary_cells=None, expected_discretionary_cells=None,
             matched_disputes=None, independently_measured_division_shares=None, independently_qualified_human_final_sports=(),
             independently_qualified_tennis_technical=False):
    sports = set(SUBCLASSES)
    ready = {s for s,result in geometric_results.items() if result and s in sports}
    all_four=ready==sports
    targets = discretionary_cells or {}
    expected = expected_discretionary_cells or {}
    discretionary = (all_four and set(targets)==sports and set(expected)==sports
                      and all(len({c for c,_ in expected[s]})>=2
                              and expected[s]=={(c,b) for c,_ in expected[s] for b in BLOCKS}
                              and set(targets[s])==expected[s] and all(row.qualifies() for row in targets[s].values())
                              for s in sports))
    disputes = (discretionary and matched_disputes is not None and set(matched_disputes)==sports
                and all(row.qualifies() for row in matched_disputes.values()))
    reach = (all_four and independently_measured_division_shares is not None
             and set(independently_measured_division_shares)==sports
             and all(Fraction(1,4)<=p<=1 for p in independently_measured_division_shares.values()))
    alternative = (not discretionary and (independently_qualified_tennis_technical or "tennis" in ready)
                   and len(sports & set(independently_qualified_human_final_sports))>=2)
    return dict(geometric_sports=sorted(ready),at_least_one=bool(ready),at_least_two=len(ready)>=2,
                all_four=all_four,ordinary_division_reach=reach,discretionary_all_four=discretionary,
                rare_visible_disputes=disputes,ordered_hybrid=alternative)
