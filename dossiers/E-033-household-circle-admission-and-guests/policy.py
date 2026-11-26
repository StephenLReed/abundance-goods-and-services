"""Reference state transitions exercised only with trusted, synthetic actors and clocks."""

from dataclasses import dataclass, field

VISIT_CAPABILITIES=frozenset({"ordinary_entry","comfort_preset"})
MAX_OFFLINE_SECONDS=300


@dataclass
class Pending:
    candidate: str
    roster_version: int
    context_scope: str
    authorized_roster: frozenset[str]
    opened: int
    review_deadline: int
    votes: set[str]=field(default_factory=set)
    accepted: bool=False


class Circle:
    """Application policy lives outside residence and safety rights."""

    def __init__(self, adult_members, legal_occupants, named_hosts):
        self.members=set(adult_members)
        self.occupants=frozenset(legal_occupants)
        self.hosts=frozenset(named_hosts)
        self.pending={}
        self.holds=set()
        self.roster_version=1
        self.history=[]

    def open(self, request, candidate, shared_context, proposer, opened=0, review_deadline=604800, verified_adult=True):
        if request in self.pending or proposer not in self.members or candidate in self.members or not shared_context or not verified_adult:
            return False
        if not 0 < review_deadline-opened <= 604800 or not self.members:
            return False
        self.pending[request]=Pending(candidate,self.roster_version,shared_context,frozenset(self.members),opened,review_deadline)
        self.history.append(("submitted",request,self.roster_version))
        return True

    def vote(self, request, adult, action, roster_version, authenticated, tick=1):
        pending=self.pending.get(request)
        if pending is None:
            return False
        current=pending.roster_version==roster_version==self.roster_version
        if not authenticated or not current or adult not in pending.authorized_roster or not pending.opened<=tick<pending.review_deadline:
            return False
        objection=pending.candidate,adult
        if action=="veto":
            self.holds.add(objection)
            pending.votes.discard(adult)
        elif action=="affirm":
            if objection in self.holds:
                return False
            pending.votes.add(adult)
        elif action=="withdraw_affirm":
            pending.votes.discard(adult)
        else:
            return False
        self.history.append((action,request,adult))
        return True

    def withdraw_objection(self, candidate, adult, authenticated):
        objection=candidate,adult
        if not authenticated or adult not in self.members or objection not in self.holds:
            return False
        self.holds.remove(objection)
        for pending in self.pending.values():
            if pending.candidate==candidate:
                pending.votes.discard(adult)
        self.history.append(("personal_withdrawal",candidate,adult))
        return True

    def accept(self, request, candidate, context_scope, authenticated, tick=1):
        pending=self.pending.get(request)
        if pending is None:
            return False
        if not authenticated or candidate!=pending.candidate or context_scope!=pending.context_scope:
            return False
        if pending.roster_version!=self.roster_version or not pending.opened<=tick<pending.review_deadline:
            return False
        pending.accepted=True
        self.history.append(("accepted",request,candidate))
        return True

    def activate(self, request, tick=2):
        pending=self.pending.get(request)
        if pending is None:
            return False
        obstructed=any((pending.candidate,member) in self.holds for member in self.members)
        if pending.roster_version!=self.roster_version or not pending.accepted or obstructed or not pending.opened<=tick<pending.review_deadline:
            return False
        if pending.votes!=self.members:
            return False
        self.members.add(pending.candidate)
        self.roster_version+=1
        self.history.append(("joined",request,pending.candidate))
        return True

    def recovered_credential(self, adult, independent_recovery):
        if not independent_recovery or adult not in self.members:
            return False
        self.roster_version+=1
        self.history.append(("verified_recovery",adult,self.roster_version))
        return True

    def documented_departure(self, adult, independent_departure_record):
        if not independent_departure_record or adult not in self.members:
            return False
        self.members.remove(adult)
        self.roster_version+=1
        self.holds={hold for hold in self.holds if hold[1]!=adult}
        self.history.append(("lawful_departure",adult,self.roster_version))
        return True

    def resident_entry(self, adult):
        return adult in self.occupants


@dataclass(frozen=True)
class Invitation:
    key: str
    host: str
    guest: str
    property_id: str
    endpoints: frozenset[str]
    capabilities: frozenset[str]
    starts: int
    ends: int


class VisitAuthority:
    def __init__(self, hosts, property_id, eligible_endpoints):
        self.hosts=set(hosts)
        self.property_id=property_id
        self.eligible_endpoints=dict(eligible_endpoints)
        self.grants={}
        self.revocations={}
        self.essential_access_audit=[]
        self.version=1

    def issue(self, invitation, authenticated_host, independent_site_permission=True):
        if invitation.host not in self.hosts or invitation.host!=authenticated_host or not independent_site_permission or invitation.key in self.grants:
            return False
        if invitation.property_id!=self.property_id or invitation.starts>=invitation.ends:
            return False
        endpoints, capabilities=invitation.endpoints,invitation.capabilities
        if not endpoints or not endpoints<=self.eligible_endpoints.keys() or not capabilities or not capabilities<=VISIT_CAPABILITIES:
            return False
        allowed=set().union(*(self.eligible_endpoints[name] for name in endpoints))
        if not capabilities<=allowed:
            return False
        self.grants[invitation.key]=invitation
        self.version+=1
        return True

    def revoke(self, key, authenticated_host, time):
        if key not in self.grants or self.grants[key].host!=authenticated_host or key in self.revocations:
            return False
        self.revocations[key]=time
        self.version+=1
        return True

    def end_host_mandate(self, host, tick, verified_site_record):
        if not verified_site_record or host not in self.hosts:
            return False
        self.hosts.remove(host)
        for key,invitation in self.grants.items():
            if invitation.host==host:
                self.revocations.setdefault(key,tick)
        self.version+=1
        return True

    def record_essential_entry(self, case, kind, verified_independent_authority):
        if not verified_independent_authority or kind!="essential_entry":
            return False
        self.essential_access_audit.append((case,kind))
        return True


class Endpoint:
    """A controller's durable high water and local clock hold across recoveries."""

    def __init__(self, property_id, name, capabilities):
        self.property_id=property_id
        self.name=name
        self.capabilities=frozenset(capabilities)
        self.last_sync=None
        self.high_water=0
        self.clock_floor=0
        self.grants={}
        self.revoked=set()
        self.clock_certain=True

    def sync(self, authority, tick, fresh_authenticated_roundtrip=True):
        if not fresh_authenticated_roundtrip or authority.property_id!=self.property_id or authority.version<self.high_water or tick<self.clock_floor:
            return False
        self.high_water=authority.version
        self.clock_floor=tick
        self.last_sync=tick
        self.grants={key:inv for key,inv in authority.grants.items() if self.name in inv.endpoints and key not in authority.revocations}
        self.revoked.update(key for key in authority.revocations if self.name in authority.grants[key].endpoints)
        self.clock_certain=True
        return True

    def guest_can(self, key, guest, action, tick):
        if tick<self.clock_floor:
            self.clock_certain=False
        else:
            self.clock_floor=tick
        if not self.clock_certain or self.last_sync is None or tick>=self.last_sync+MAX_OFFLINE_SECONDS:
            return False
        invite=self.grants.get(key)
        return (
            invite is not None and key not in self.revoked and invite.guest==guest
            and self.name in invite.endpoints and action in invite.capabilities and action in self.capabilities
            and invite.starts<=tick<invite.ends
        )

    def restart_after_restore(self):
        self.grants={}
        self.last_sync=None

    @staticmethod
    def egress(trusted_local_manual_release):
        return bool(trusted_local_manual_release)
