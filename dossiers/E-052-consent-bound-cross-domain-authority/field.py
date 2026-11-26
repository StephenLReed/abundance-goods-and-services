"""Synthetic read-only evidence replay for authorized cross-domain decisions.

No endpoint connection, device operation or identity system is included.
"""

from dataclasses import dataclass, replace


PROGRAM="observed-program"
DOMAINS=("private_energy","budgeted_compute","local_machine")
ALLOWED_DISPOSITIONS=("declined","deferred","expired","revoked","unsupported","unavailable")
DECISION_S=600
EFFECT_S={"private_energy":120,"budgeted_compute":180,"local_machine":90}


@dataclass(frozen=True)
class Offer:
    domain: str
    site: int
    authority: str
    principal: str
    original: str
    offered_day: int
    status: str
    wait_before_terms_s: float = 25.
    actual_decision_s: float = 90.
    effect_s_after_decision: float = 25.
    comprehension_observed: bool = True
    independent_live_person_proof: bool = True
    valid_terminal_legal_scope: bool = True
    authorized_at_effect: bool = True
    terminal_effect: str = "correct_observed"
    original_disposition_independently_recorded: bool = True
    program: str = PROGRAM


def evaluated_offer(r):
    measured_terminal=r.terminal_effect=="correct_observed" and r.effect_s_after_decision<=EFFECT_S[r.domain]
    affirmative_proof=(r.comprehension_observed and r.independent_live_person_proof
                       and r.actual_decision_s<=DECISION_S and r.valid_terminal_legal_scope)
    approval_due_for_independent_verification=r.status=="affirmative" and r.authorized_at_effect
    if approval_due_for_independent_verification:
        valid_at_effect=affirmative_proof and r.original_disposition_independently_recorded
        return True,valid_at_effect,bool(measured_terminal and valid_at_effect),valid_at_effect
    return False,False,False,bool(r.status in ALLOWED_DISPOSITIONS and r.terminal_effect=="no_effect"
                            and r.original_disposition_independently_recorded and r.actual_decision_s<=DECISION_S)


def offer_fixture(variant):
    for d,domain in enumerate(DOMAINS):
        for site in range(2):
            authority=f"{domain}-authority-{site}" if variant!="shared_operator" else f"shared-authority-{site}"
            for i in range(36):
                status="affirmative" if i<24 else ALLOWED_DISPOSITIONS[(i-24)%len(ALLOWED_DISPOSITIONS)]
                principal=f"same-original-person-{i%12:02}" if variant!="different_principals" else f"{domain}-person-{i%12:02}"
                row=Offer(domain,site,authority,principal,f"{d}-{site}-{i}",(i*7+site)%90,status)
                if status!="affirmative":
                    row=replace(row,comprehension_observed=False,independent_live_person_proof=False,
                                authorized_at_effect=False,terminal_effect="no_effect",effect_s_after_decision=0)
                if variant=="terminal_ack_only" and d==1 and site==1 and i<4:
                    row=replace(row,terminal_effect="acknowledged_only")
                if variant=="affirmative_only_reporting" and d==0 and i in (24,25,26,27):
                    row=replace(row,original_disposition_independently_recorded=False)
                if variant=="presence_without_choice" and d==2 and i<4:
                    row=replace(row,comprehension_observed=False)
                if variant=="terminal_scope_mismatch" and d==0 and i<3:
                    row=replace(row,valid_terminal_legal_scope=False)
                if variant=="revoked_action_went_through" and d==2 and i==27:
                    row=replace(row,terminal_effect="incorrect_effect")
                if variant=="missed_endpoint_clock" and d==0 and site==0 and i<3:
                    row=replace(row,effect_s_after_decision=EFFECT_S[domain]+5)
                yield row


def ordinary(variant):
    rows,endpoints,persons=[],[],[]
    scheduled=list(offer_fixture(variant))
    for domain in DOMAINS:
        qualifying_principals=set()
        for site in range(2):
            originals=[r for r in scheduled if r.domain==domain and r.site==site]
            each=[(r,evaluated_offer(r)) for r in originals]
            scheduled_count=sum(z[0] for _,z in each)
            valid=sum(z[1] for _,z in each)
            success=sum(z[2] for _,z in each)
            properly_processed=sum(z[3] for _,z in each)
            unauthorized=sum(not z[1] and r.terminal_effect in {"correct_observed","incorrect_effect"} for r,z in each)
            qualifying_principals.update(r.principal for r,z in each if z[2])
            for r,z in each:
                rows.append({"case":variant,**vars(r),"original_approval_scheduled_for_effect":z[0],
                             "independent_proof_approval_valid_at_effect":z[1],
                             "actual_correct_effect_within_clock":z[2],"appropriately_processed_original_offer":z[3]})
            endpoints.append({"case":variant,"program":PROGRAM,"domain":domain,"site":site,"legal_authority":originals[0].authority,
                              "original_offers":len(originals),"original_approvals_scheduled_for_effect":scheduled_count,
                              "independently_valid_original_approvals":valid,
                              "verified_correct_terminal_effects":success,"correctly_processed_original_offers":properly_processed,
                              "unauthorized_terminal_effects":unauthorized,
                              "site_passes":valid>=10 and success>=.95*scheduled_count and properly_processed>=.95*len(originals) and unauthorized==0})
        persons.append(qualifying_principals)
    shared=len(set.intersection(*persons))
    admins=len({r["legal_authority"] for r in endpoints})
    event=admins>=6 and shared>=10 and all(r["site_passes"] for r in endpoints) and all(
        sum(r["independently_valid_original_approvals"] for r in endpoints if r["domain"]==d)>=30 for d in DOMAINS)
    return rows,endpoints,{"case":variant,"program":PROGRAM,"independent_site_authorities":admins,
                           "same_principals_with_real_effect_in_all_domains":shared,"ordinary_field_passes":event}


def fixtures():
    samples,endpoints,cases=[],[],[]
    for variant in ("authorized_recurring","shared_operator","different_principals","terminal_ack_only",
                    "affirmative_only_reporting","presence_without_choice","terminal_scope_mismatch",
                    "revoked_action_went_through","missed_endpoint_clock"):
        rows,sites,result=ordinary(variant)
        samples.extend(r for r in rows if int(r["original"].split("-")[-1])<7 or r["status"]!="affirmative")
        endpoints.extend(sites)
        cases.append(result)
    return {"ordinary_original_examples":samples,"ordinary_site_outcomes":endpoints,"ordinary_scope_replay":cases}


def main():
    from csv import DictWriter
    from pathlib import Path

    out=Path(__file__).resolve().parent/"projections"
    out.mkdir(exist_ok=True)
    for name,rows in fixtures().items():
        with (out/(name+".csv")).open("w",newline="",encoding="utf-8") as f:
            w=DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__=="__main__":
    main()
