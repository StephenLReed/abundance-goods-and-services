"""Audit frozen 2036 household pet care sessions and independent exam validation."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta


YEAR_START = date(2036,1,1)
YEAR_END = date(2036,12,31)
REVIEW_END = date(2038,9,30)
CORE = ("walk","groom","cleanup","observation")
EXTENDED = (*CORE,"feed","play")


@dataclass(frozen=True)
class Home:
    home_id: str
    independently_verified_operating_household: str
    provider_offer: str
    independently_verified_provider_control: str
    paid_us_occupied_and_coordinated: bool
    original_eligibility_work_and_refusals_audited: bool
    applicable_scope_and_independent_safety_verified: bool

    def allowed(self):
        return (all((self.home_id,self.independently_verified_operating_household,self.provider_offer,
                     self.independently_verified_provider_control))
                and self.paid_us_occupied_and_coordinated
                and self.original_eligibility_work_and_refusals_audited
                and self.applicable_scope_and_independent_safety_verified)


@dataclass(frozen=True)
class Job:
    job_id: str
    home_id: str
    animal_id: str
    species: str
    family: str
    scheduled_date: date
    preregistered_on: date
    evidence_date: date
    admitted_after_prequalified_review: bool
    eligible_in_prespecified_original_selection: bool
    independently_accepted_timed_first_outcome: bool
    physically_machine_performed: bool
    routine_control_or_corrective_human_takeover: bool
    independent_welfare_and_family_result_confirmed: bool
    vet_reviewed_walk_route_and_handoff: bool = False
    actual_sustained_walk_minutes: float = 0
    legal_route_id: str = ""
    ordinary_public_route: bool = False
    observed_route_variations: frozenset[str] = frozenset()
    external_ordinary_cleanup: bool = False
    verified_noninvasive_dimensions: int = 0
    independent_reference_and_referral_path_verified: bool = False
    disposition: str = ""

    def admitted(self):
        return self.admitted_after_prequalified_review or self.eligible_in_prespecified_original_selection

    def passes(self):
        if not (self.job_id and self.home_id and self.animal_id and self.species
                and self.preregistered_on < self.scheduled_date <= self.evidence_date <= REVIEW_END
                and self.independently_accepted_timed_first_outcome and self.physically_machine_performed
                and not self.routine_control_or_corrective_human_takeover
                and self.independent_welfare_and_family_result_confirmed):
            return False
        if self.family == "walk":
            return (self.species == "dog" and self.actual_sustained_walk_minutes >= 10
                    and self.vet_reviewed_walk_route_and_handoff and bool(self.legal_route_id))
        if self.family == "observation":
            return (self.verified_noninvasive_dimensions >= 2 and self.independent_reference_and_referral_path_verified)
        return self.family in EXTENDED


@dataclass(frozen=True)
class Validation:
    test_id: str
    animal_id: str
    audited_protocol: str
    recorded_on: date
    evidence_date: date
    reference_disposition: str
    machine_supported_disposition: str
    independently_adjudicated_in_person: bool
    protocol_prespecified_and_machine_inputs_verified: bool


@dataclass(frozen=True)
class Exam:
    home_id: str
    animal_id: str
    date: date
    evidence_date: date
    paid_authorized_and_in_scope: bool
    independently_confirmed_governed_veterinary_exam: bool
    verified_machine_performed_prespecified_components: int
    audited_protocol: str


def validate_exam(rows):
    if len({r.test_id for r in rows}) != len(rows) or len({r.animal_id for r in rows}) != len(rows):
        raise ValueError("Use one independently sampled animal per original validation record.")
    valid = [r for r in rows if r.test_id and r.animal_id and r.audited_protocol
             and r.recorded_on <= min(YEAR_END,r.evidence_date) <= REVIEW_END
             and r.evidence_date <= REVIEW_END and r.independently_adjudicated_in_person
             and r.protocol_prespecified_and_machine_inputs_verified]
    if len(valid) != len(rows) or len({r.audited_protocol for r in valid})!=1:
        return False
    urgent = [r for r in valid if r.reference_disposition=="urgent"]
    agreement = sum(bool(r.reference_disposition) and r.reference_disposition==r.machine_supported_disposition for r in valid)
    return (len(valid)>=30 and len(urgent)>=5 and all(r.machine_supported_disposition=="urgent" for r in urgent)
            and 10*agreement>=9*len(valid))


def sufficient(homes):
    # If two qualifying homes have different households and independent providers,
    # they can seed a five-home sample, assuming at least five household operators.
    by_owner = defaultdict(set)
    for h in homes:
        by_owner[h.independently_verified_operating_household].add(h.independently_verified_provider_control)
    return len(by_owner)>=5 and len(set.union(*by_owner.values()))>=2


def trial(jobs,start):
    accepted = [r for r in jobs if r.passes()]
    blocks = {(r.scheduled_date-start).days//30 for r in accepted}
    return len(jobs)>=20 and 10*len(accepted)>=9*len(jobs) and blocks=={0,1,2}


def public_trial(jobs,start):
    routes = Counter(r.legal_route_id for r in jobs if r.legal_route_id)
    verified = [r for r in jobs if r.passes()]
    variety = set().union(*(r.observed_route_variations for r in verified))
    return (sum(n>=5 for n in routes.values())>=2
            and {"public_interaction","surface_change","constraint_change"}<=variety and trial(jobs,start))


def resolve(homes,jobs,start,validation=(),exams=()):
    end = start+timedelta(days=89)
    if not YEAR_START<=start<=end<=YEAR_END:
        raise ValueError("Freeze a complete 90 days inside 2036.")
    if len({h.home_id for h in homes})!=len(homes) or len({r.job_id for r in jobs})!=len(jobs):
        raise ValueError("One original record for each home or prospectively scheduled job.")
    allowed = {h.home_id:h for h in homes if h.allowed()}
    in_scope = [r for r in jobs if start<=r.scheduled_date<=end and r.home_id in allowed]
    original = [r for r in in_scope if r.admitted()]
    per_home = defaultdict(list)
    for r in original:
        per_home[r.family,r.home_id].append(r)
    qualified = {family:{h for h in allowed if trial(per_home[family,h],start)} for family in EXTENDED}
    public = {h for h in allowed if public_trial([r for r in per_home["walk",h] if r.ordinary_public_route],start)}
    outside = {h for h in allowed if trial([r for r in per_home["cleanup",h] if r.external_ordinary_cleanup],start)}
    same = set.intersection(*(qualified[f] for f in CORE))
    def network(ids):
        return sufficient([allowed[h] for h in ids])
    external_validation = validate_exam(validation)
    protocols={r.audited_protocol for r in validation}
    validation_animals={r.animal_id for r in validation}
    obs_animals={(home,r.animal_id) for home in qualified["observation"] for r in per_home["observation",home]
                 if r.passes()}
    observed_exams = {r.home_id for r in exams if external_validation and (r.home_id,r.animal_id) in obs_animals
                      and r.animal_id not in validation_animals and r.audited_protocol in protocols
                      and start<=r.date<=end and r.date<=r.evidence_date<=REVIEW_END
                      and r.paid_authorized_and_in_scope and r.independently_confirmed_governed_veterinary_exam
                      and r.verified_machine_performed_prespecified_components>=2}
    return dict(passes_by_family={f:network(q) for f,q in qualified.items()},
                joint_core=all(network(qualified[f]) for f in CORE), same_home_core=network(same),
                expanded=all(network(qualified[f]) for f in EXTENDED), ordinary_public_walk=network(public),
                outdoor_cleanup=network(outside), authorized_checkup=network(observed_exams),
                clinical_validation=external_validation,
                qualifying_addresses={f:sorted(q) for f,q in qualified.items()},
                same_home_animals={h:{f:sorted({(r.species,r.animal_id) for r in per_home[f,h] if r.passes()})
                                      for f in CORE} for h in sorted(same)},
                all_original_dispositions=dict(Counter(r.disposition for r in original)),
                ex_ante_exclusions=len(in_scope)-len(original), original_eligible_jobs=len(original))
