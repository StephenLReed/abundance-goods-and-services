"""Deterministic masked observer tests and authority-only routing fixtures."""

from functools import lru_cache
from math import exp, lgamma, log, log1p
from random import Random

VANTAGES=("predeclared_adjacent","behind_and_above","declared_reflective")


@lru_cache(maxsize=None)
def binom_cdf(k,n,p):
    if k<0:
        return 0.
    if k>=n or p==0:
        return 1.
    if p==1:
        return 0.
    base=lgamma(n+1)
    return min(1.,sum(exp(base-lgamma(i+1)-lgamma(n-i+1)+i*log(p)+(n-i)*log1p(-p)) for i in range(k+1)))


@lru_cache(maxsize=None)
def exact_upper(correct,n):
    if not n or correct==n:
        return 1.
    left,right=0.,1.
    for _ in range(32):
        p=(left+right)/2
        if binom_cdf(correct,n,p)>.05:
            left=p
        else:
            right=p
    return right


def precision():
    for n in (400,650,850,1100,1600,2400):
        lo,hi=-1,n
        while hi-lo>1:
            k=(lo+hi)//2
            if binom_cdf(k,n,.55)<=.05:
                lo=k
            else:
                hi=k
        yield {"independent_original_forced_choices":n,"largest_accepted_number_of_correct_unauthorized_guesses":lo,
               "cutoff_test_size_at_p_0_55":round(binom_cdf(lo,n,.55),9),
               "power_at_true_0_50":round(binom_cdf(lo,n,.50),9),
               "power_at_true_0_52":round(binom_cdf(lo,n,.52),9)}


def trial_data(fixture, vantage):
    pattern=[5]*65
    missing=set()
    if fixture=="one_leaking_vantage_hidden_by_pooling":
        pattern=([7]*24+[6]*41) if vantage=="declared_reflective" else [4]*65
    if fixture=="observer_repeated_in_same_context":
        pattern=[10]*32+[5]+[0]*32
    if fixture=="refused_observer_responses" and vantage=="predeclared_adjacent":
        missing={(s,j) for s in range(40) for j in (9,)}
    rng=Random(5521)
    for cluster,correct in enumerate(pattern):
        targets=[0,1]*5
        rng.shuffle(targets)
        correct_index=set(rng.sample(range(10),correct))
        for j,target in enumerate(targets):
            observed=(cluster,j) not in missing
            guess=(target if j in correct_index else 1-target) if observed else ""
            yield {"fixture":fixture,"vantage":vantage,"independent_site_view_cluster":cluster,"original_item":j,
                   "frozen_dummy_target":target,"masked_observer_guess":guess,"independent_result_available":observed}


def observer_gate(rows):
    counts={}
    target_counts=[0,0]
    for r in rows:
        target=r["frozen_dummy_target"]
        target_counts[target]+=1
        n,correct,unknown=counts.get(r["independent_site_view_cluster"],(0,0,0))
        measured=r["independent_result_available"]
        counts[r["independent_site_view_cluster"]]=(n+1,correct+(measured and r["masked_observer_guess"]==target),unknown+(not measured))
    if target_counts[0]!=target_counts[1]:
        raise ValueError("Frozen two-alternative assignments must be balanced.")
    n,correct,unknown=(sum(c[i] for c in counts.values()) for i in range(3))
    exact=exact_upper(correct+unknown,n)
    clusters=list(counts.values())
    rng=Random(52019)
    estimates=[]
    for _ in range(599):
        replicas=rng.choices(clusters,k=len(clusters))
        estimates.append(sum(c[1]+c[2] for c in replicas)/sum(c[0] for c in replicas))
    cluster_upper=sorted(estimates)[569]
    ceiling=max(exact,cluster_upper)
    return {"original_items":n,"answered_correctly":correct,"unresolved_counted_as_possible_correct":unknown,
            "site_view_clusters":len(clusters),"exact_one_sided_upper_if_independent":round(exact,8),
            "cluster_bootstrap_upper":round(cluster_upper,8),"governing_one_sided_upper":round(ceiling,8),
            "upper_at_most_55_percent":n>=650 and ceiling<=.55}



def benchmark():
    cases=("masked_safe","one_leaking_vantage_hidden_by_pooling","observer_repeated_in_same_context","refused_observer_responses")
    audits,examples=[],[]
    for s in cases:
        for v in VANTAGES:
            rows=list(trial_data(s,v))
            audits.append({"fixture":s,"vantage":v,**observer_gate(rows)})
            examples.extend(a for a in rows if a["independent_site_view_cluster"]<3)
    return audits,examples


def routing():
    # These are dummy authorization claims, never actual surveillance or display controls.
    for name, principal, live_grant, approved_path, physically_private, local_trust, content_receipt, expected in (
        ("same_principal_authorized_surface",True,True,True,True,True,True,True),
        ("lens_unavailable_private_surface_explicitly_qualified",True,True,True,True,True,True,True),
        ("nearby_surface_is_public",True,True,True,False,True,True,False),
        ("audience_moves_into_view",True,True,True,False,True,True,False),
        ("previous_principal_left_desk",False,True,True,True,True,True,False),
        ("scope_revoked_after_queue",True,False,True,True,True,True,False),
        ("untrusted_offline_state",True,True,True,True,False,True,False),
        ("replacement_display_without_registration",True,True,False,True,True,True,False),
        ("different_private_task_pasted_by_broker",True,True,True,True,True,False,False),
    ):
        passed=all((principal,live_grant,approved_path,physically_private,local_trust,content_receipt))
        assert passed==expected
        yield {"fixture":name,"intended_principal_still_confirmed":principal,"authorized_at_commit":live_grant,
               "approved_destination":approved_path,"selected_physical_view_remains_private":physically_private,
               "current_trust_available":local_trust,"same_authorized_semantic_payload":content_receipt,
               "private_output_permitted":passed,"public_fallback_used":False}
