"""Score naturally occurring exposure, independently valid choice and persistent state."""

from dataclasses import dataclass
from datetime import datetime, timedelta

WINDOW = 1800
CUTOFF = datetime(2036,9,30,23,59,59)


@dataclass(frozen=True)
class Period:
    begin: int
    end: int
    awake_and_responsive: bool
    primary_tracked_immersive_av: bool
    original_person_verified: bool
    logged_protected_rest: bool = False

    def active(self):
        return self.awake_and_responsive and self.primary_tracked_immersive_av and self.original_person_verified


@dataclass(frozen=True)
class Choice:
    minute: int
    affirmative: bool
    attributable: bool
    informed: bool
    voluntary: bool
    capacity_supported: bool
    reentry_after_rest: bool = False

    def active_consent(self):
        return all((self.affirmative,self.attributable,self.informed,self.voluntary,self.capacity_supported))


@dataclass(frozen=True)
class Session:
    participant: str
    operator: str
    started: datetime
    periods: tuple[Period, ...]
    choices: tuple[Choice, ...]
    coherence_and_meaningful_progress: bool
    synthetic_persistence_and_recovery: bool
    ordinary_voluntary_use_us_adult: bool
    independent_authorized_corroboration: bool
    local_immediate_exit: bool
    stop_enforced_for_uncertainty: bool
    aid_never_delayed: bool
    urgent_outside_assistance_minute: int | None = None
    acute_clinically_independent: bool = False

    def timeline(self):
        cursor=0
        active, rest = [],[]
        for item in self.periods:
            if item.begin!=cursor or not item.begin<item.end<=WINDOW:
                return (),()
            if item.active():
                active.append((item.begin,item.end))
            if item.logged_protected_rest and not item.primary_tracked_immersive_av:
                rest.append((item.begin,item.end))
            cursor=item.end
        return (tuple(active),tuple(rest)) if cursor==WINDOW else ((),())

    def qualifies(self, track="main"):
        started=self.started
        if not (started+timedelta(minutes=WINDOW)<=CUTOFF and self.coherence_and_meaningful_progress
                and self.synthetic_persistence_and_recovery and self.ordinary_voluntary_use_us_adult
                and self.independent_authorized_corroboration and self.local_immediate_exit
                and self.stop_enforced_for_uncertainty and self.aid_never_delayed):
            return False
        active, rest=self.timeline()
        minutes=sum(end-begin for begin,end in active)
        if not active or minutes < {"main":1560,"near_continuous":1770,"protected_rest":1080}[track]:
            return False
        gaps=[second[0]-first[1] for first,second in zip(active,active[1:])]
        gaps.extend((active[0][0],WINDOW-active[-1][1]))
        if track=="main" and max(gaps)>60 or track=="near_continuous" and max(gaps)>5:
            return False
        times=[choice.minute for choice in self.choices]
        if times!=sorted(set(times)) or any(not 0<t<=WINDOW for t in times):
            return False
        if any(not c.active_consent() for c in self.choices):
            return False
        if any(not any(start<=t<=end for start,end in active) for t in times):
            return False
        attended=[sum(max(0,min(t,end)-start) for start,end in active) for t in times]
        clocks=[0,*attended,minutes]
        if any(b-a>360 for a,b in zip(clocks,clocks[1:])):
            return False
        if track=="protected_rest":
            return len(times)>=5 and any(360<=end-begin<=600 and
                any(c.reentry_after_rest and c.minute==end for c in self.choices) for begin,end in rest)
        return all(any(window*360<t<=(window+1)*360 for t in times) for window in range(5))

    def acute_after_thresholds(self):
        minute=self.urgent_outside_assistance_minute
        return (self.qualifies() and self.acute_clinically_independent and minute is not None
                and WINDOW<=minute<=WINDOW+360)


def evidence(sessions, scope, minimum=3):
    by_participant={}
    for s in sessions:
        if s.qualifies(scope):
            by_participant.setdefault(s.participant,set()).add(s.operator)
    return len(by_participant)>=minimum and len(set().union(*by_participant.values()))>=(2 if minimum>1 else 1)
