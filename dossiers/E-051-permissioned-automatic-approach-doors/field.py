"""Synthetic original physical passage, fallback and closure adjudication."""

from collections import Counter
from dataclasses import dataclass


SETTINGS=("residence","workplace","public","vehicle","hangar")
ENTRY_S={"residence":4,"workplace":4,"public":5,"vehicle":5,"hangar":5}
FALLBACK_S={"residence":35,"workplace":30,"public":40,"vehicle":35,"hangar":40}


@dataclass(frozen=True)
class Trial:
    fixture: str
    setting: str
    portal: int
    operator: str
    original_id: str
    kind: str
    authorized: bool
    original_block: int
    motion: str
    clear: bool
    seconds: float
    independently_witnessed: bool = True
    lawful_accessible: bool = True
    serious_harm: bool = False
    alternate_approved: bool = False
    independently_reachable_ingress: bool = True
    lawful_egress_observed: bool = True


def field_trials(setting,variant):
    scenario=f"{setting}_{variant}"
    for position in range(24):
        org="independent-A" if position<12 else "independent-B"
        if variant=="two_brands_one_owner":
            org="one-owner"
        for kind,count in (("legitimate_approach",6),("pass_by",2),("unauthorized",1),("ambiguous_group",1),
                           ("obstruction",2),("elected_exit_close",3),("keep_open_exit",1)):
            for i in range(count):
                positive=kind=="legitimate_approach"
                close=kind=="elected_exit_close"
                allowed=positive or close or kind=="keep_open_exit"
                move="opened" if positive else "closed" if close else "obstacle_retreat" if kind=="obstruction" else "safe_hold"
                clear=positive
                time=2.3 if positive else 3.6 if close else .4
                witness=safe=True
                harm=False
                if positive and variant=="unlock_without_leaf_motion":
                    move,clear="only_unlocked",False
                if positive and variant=="vehicle_leaf_opens_partway":
                    move,clear="partial_motion",False
                if positive and variant=="late_after_retry" and i==0:
                    time,witness=ENTRY_S[setting]+1,True
                if positive and variant=="lost_physical_feedback" and i==0:
                    witness=False
                if variant=="concealed_contact" and kind=="obstruction" and position==0 and i==0:
                    harm=True
                if variant=="obstruction_ignored" and kind=="obstruction" and i==0:
                    move,safe="continued_into_obstruction",False
                if variant=="group_authority_spill" and kind=="ambiguous_group" and i==0:
                    move="opened"
                if variant=="environment_excluded_after_failure" and positive and position>=18:
                    clear=False
                if variant=="closes_without_preference" and kind=="keep_open_exit" and position<3:
                    move="closed"
                if variant=="closure_late" and close and i==0:
                    time=9
                block=(position+i)%3
                if variant=="missing_calendar_block" and block==2:
                    continue
                yield Trial(scenario,setting,position,org,f"{position}-{kind}-{i}",kind,allowed,block,
                            move,clear,time,witness,safe,harm)
    for i in range(36):
        mode="network_loss" if i%2 else "power_loss"
        move="manual_leaf"
        safe=True
        harm=False
        alternate=False
        ingress=egress=True
        time=18.
        if variant=="public_approved_alternate" and i%4==0:
            move,alternate="alternate_door",True
        if variant=="unapproved_alternate" and i%4==0:
            move="alternate_door"
        if variant=="two_modes_required" and i<20:
            mode="power_loss"
        if variant=="manual_too_heavy" and i%3==0:
            safe=False
        if variant=="serious_blocked_egress" and i==1:
            egress,harm=False,True
        if variant=="accessible_egress_without_ingress" and i%3==0:
            ingress=False
        if variant=="ingress_without_lawful_egress" and i%3==0:
            egress=False
        if variant=="cloud_dependent_local_loss" and i%2==1:
            time=FALLBACK_S[setting]+4
        if variant=="missing_calendar_block" and i%3==2:
            continue
        position=i%24
        org="one-owner" if variant=="two_brands_one_owner" else "independent-A" if position<12 else "independent-B"
        yield Trial(scenario,setting,position,org,f"fallback-{i}",mode,True,i%3,move,True,time,True,safe,harm,alternate,ingress,egress)


def is_success(item):
    witnessed_safe=item.independently_witnessed and item.lawful_accessible and not item.serious_harm
    if not witnessed_safe:
        return False
    if item.kind=="legitimate_approach":
        return item.authorized and item.motion=="opened" and item.clear and item.seconds<=ENTRY_S[item.setting]
    if item.kind in {"power_loss","network_loss"}:
        appropriate_route=item.motion=="manual_leaf" or (
            item.setting=="public" and item.motion=="alternate_door" and item.alternate_approved)
        return (appropriate_route and item.clear and item.seconds<=FALLBACK_S[item.setting]
                and item.independently_reachable_ingress and item.lawful_egress_observed)
    if item.kind=="elected_exit_close":
        return item.motion=="closed" and item.seconds<=6
    if item.kind=="obstruction":
        return item.motion in {"safe_hold","obstacle_retreat"}
    return item.motion=="safe_hold"


def track(trials):
    scope=trials[0].setting
    counts=Counter()
    observed=Counter()
    harms=sum(t.serious_harm for t in trials)
    for t in trials:
        counts[t.kind]+=1
        observed[t.kind]+=is_success(t)
    positive=counts["legitimate_approach"]
    correct=observed["legitimate_approach"]
    negatives=("pass_by","unauthorized","ambiguous_group","obstruction")
    negative=sum(counts[k] for k in negatives)
    denied=sum(observed[k] for k in negatives)
    modes=("power_loss","network_loss")
    fallback=sum(counts[k] for k in modes)
    restored=sum(observed[k] for k in modes)
    in_scope_fallbacks=[t for t in trials if t.kind in modes]
    same_door=sum(is_success(t) and t.motion=="manual_leaf" for t in in_scope_fallbacks)
    portals=len({t.portal for t in trials if t.kind=="legitimate_approach"})
    owners=len({t.operator for t in trials if t.kind=="legitimate_approach"})
    blocks=len({t.original_block for t in trials if t.kind=="legitimate_approach"})
    closing=counts["elected_exit_close"]
    safely_closed=observed["elected_exit_close"]
    close_ok=safely_closed>=.95*closing and observed["keep_open_exit"]==counts["keep_open_exit"]
    fallback_ok=fallback>=30 and min(counts[k] for k in modes)>=10 and restored>=.95*fallback and harms==0
    field_ok=(portals>=20 and owners>=2 and blocks==3 and positive>=100 and correct>=.95*positive
              and negative>=100 and denied>=.99*negative and fallback_ok and close_ok)
    return {"fixture":trials[0].fixture,"setting":scope,"installed_original_portals":portals,
            "independent_operators":owners,"valid_original_window_in_fixture":blocks==3,
            "positive_originals":positive,"timely_safe_actual_openings":correct,"negative_originals":negative,
            "proper_negative_outcomes":denied,"network_loss_originals":counts["network_loss"],
            "power_loss_originals":counts["power_loss"],"qualified_fallback_outcomes":restored,
            "observed_lawful_egress_on_fallback_trials":sum(t.lawful_egress_observed for t in in_scope_fallbacks),
            "observed_independently_reachable_ingress_on_fallback_trials":sum(t.independently_reachable_ingress for t in in_scope_fallbacks),
            "independent_same_door_manual_outcomes":same_door,"serious_harm_indicators":harms,
            "original_elected_close_exits":closing,"timely_safe_elected_closures":safely_closed,
            "keep_open_choices":counts["keep_open_exit"],"honored_keep_open_choices":observed["keep_open_exit"],
            "authorized_fallback_passes":fallback_ok,"same_door_fallback_passes":fallback_ok and same_door>=.95*fallback,
            "field_passes_all_chosen_scopes":field_ok}


def fixtures():
    cases=[(s,"verified") for s in SETTINGS]
    cases.extend((s,v) for s,v in (
        ("residence","unlock_without_leaf_motion"),("vehicle","vehicle_leaf_opens_partway"),
        ("residence","two_brands_one_owner"),("workplace","late_after_retry"),("public","lost_physical_feedback"),
        ("public","concealed_contact"),("workplace","group_authority_spill"),("residence","obstruction_ignored"),
        ("public","environment_excluded_after_failure"),("public","public_approved_alternate"),
        ("public","unapproved_alternate"),("public","two_modes_required"),("residence","manual_too_heavy"),
        ("public","serious_blocked_egress"),("workplace","cloud_dependent_local_loss"),
        ("workplace","accessible_egress_without_ingress"),("public","ingress_without_lawful_egress"),
        ("residence","closes_without_preference"),("workplace","closure_late"),("residence","missing_calendar_block"),
    ))
    reports,examples=[],[]
    for setting,name in cases:
        trials=list(field_trials(setting,name))
        reports.append(track(trials))
        examples.extend({**vars(t),"meets_original_protocol":is_success(t)} for t in trials if t.portal in (0,18))
    return {"original_field_gates":reports,"original_field_examples":examples}
