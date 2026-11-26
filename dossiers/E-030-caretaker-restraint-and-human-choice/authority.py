"""Small synthetic downstream interlock. All clocks are seconds on an injected local clock."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Proposal:
    case: str
    action_digest: str
    family: str
    deadline: float
    version: int
    epoch: int
    roles: tuple[str, ...]


@dataclass(frozen=True)
class Decision:
    case: str
    action_digest: str
    family: str
    role: str
    person: str
    choice: str
    version: int
    epoch: int
    issued: float
    expires: float


class Target:
    """The target owns the last gate, action state, replay key and correction clock."""

    def __init__(self, principals, approved_cases, approved_holds=None):
        self.principals = principals
        self.approved_cases = approved_cases
        self.approved_holds = approved_holds or {}
        self.version = 1
        self.epoch = 1
        self.holds = {}
        self.results = {}
        self.closed = set()

    def pause(self, case, now, duration, independently_observed_condition):
        mandate = self.approved_holds.get(case)
        unavailable = case in self.holds or case in self.closed or case in self.results
        if mandate is None or unavailable:
            return "no_change"
        condition, duration_limit = mandate
        if condition != independently_observed_condition or not 0 < duration <= min(60, duration_limit):
            return "no_change"
        self.holds[case] = now + duration
        return "temporary_hold"

    def tick(self, case, now):
        if case in self.holds and self.holds[case] <= now:
            del self.holds[case]
            self.closed.add(case)
            return "ordinary_human_path"
        return "no_change"

    def stop(self, case, person):
        if person not in self.principals.get(case, {}):
            return "no_change"
        if case in self.results:
            return "refer_committed_case_for_human_correction"
        self.closed.add(case)
        self.holds.pop(case, None)
        return "protected_stop"

    def resolve(self, proposal, decisions, now):
        case = proposal.case
        self.tick(case, now)
        if case in self.closed or case in self.results:
            return "no_change"
        if now >= proposal.deadline or (proposal.version, proposal.epoch) != (self.version, self.epoch):
            return "no_change"
        authorized = self.approved_cases.get(case)
        if authorized != (proposal.family, proposal.action_digest, proposal.roles):
            return "no_change"
        valid = []
        for decision in decisions:
            declared = self.principals.get(case, {}).get(decision.person)
            scope = (decision.case, decision.action_digest, decision.family, decision.version, decision.epoch)
            required_scope = (case, proposal.action_digest, proposal.family, self.version, self.epoch)
            if (
                scope == required_scope
                and declared == decision.role
                and decision.role in proposal.roles
                and decision.issued <= now < decision.expires
                and decision.choice in {"approve", "refuse", "defer"}
            ):
                valid.append(decision)
        if any(item.choice != "approve" for item in valid):
            self.closed.add(case)
            self.holds.pop(case, None)
            return "preserved_human_choice"
        if {item.role for item in valid} != set(proposal.roles) or not proposal.roles:
            return "await_independent_decision"
        self.results[case] = proposal.action_digest
        self.holds.pop(case, None)
        return "committed_once"
