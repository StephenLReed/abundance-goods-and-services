"""Design-based synthetic adjudication of original professional review episodes."""

from collections import defaultdict
from random import Random

from records import Evidence, classify


CLASSES=("report","contract")
SECTORS=(
    ("commercial_professional",(.26,.27)),
    ("financial_legal_and_regulated",(.17,.24)),
    ("industrial_and_field",(.19,.16)),
    ("public_and_civic",(.14,.15)),
    ("education_health_and_research",(.18,.12)),
    ("independent_professional",(.06,.06)),
)
SCENARIOS={
    "base":((.34,.26),(.035,.025),.025,.01),
    "central":((.55,.45),(.078,.057),.018,.013),
    "series_high":((.91,.86),(.213,.17),.010,.014),
    "both_near_half":((.515,.505),(.11,.107),.025,.035),
    "paper_first_then_projected":((.91,.86),(.007,.006),.01,.01),
    "counterparty_evidence_withheld":((.74,.66),(.16,.15),.20,.04),
    "one_class_only":((.78,.42),(.16,.15),.02,.02),
}
SECTOR_ADJUSTMENTS=(.06,.02,-.07,-.04,-.015,-.07)


def records(scenario,inputs):
    """Yield one row per original reader, document and version inside each class."""
    rng=Random(250318)
    native,projection,unknown,unknown_projection=inputs
    for s,(sector,_) in enumerate(SECTORS):
        for organization in range(32):
            variance=rng.uniform(-.20,.20)
            org_probability=rng.uniform(.45,.94)
            engaged_teams=[rng.uniform(.56,.91) for _ in range(4)]
            for c,kind in enumerate(CLASSES):
                document_probabilities=[rng.uniform(.55,.94) for _ in range(8)]
                for episode in range(24):
                    team=episode//6
                    document=episode//3
                    reviewer=episode%3
                    doc_probability=document_probabilities[document]
                    reader_probability=rng.uniform(.57,.92)
                    verified=rng.random()>unknown
                    strict=rng.random()<max(0,min(.99,native[c]+SECTOR_ADJUSTMENTS[s]+variance))
                    projected=strict and rng.random()<projection[c]
                    verified_projection=projected and rng.random()>unknown_projection
                    alternative_digital=rng.random()<.92
                    later_only=scenario=="paper_first_then_projected" and not strict
                    if strict:
                        mode="projected" if projected else "screen"
                    else:
                        mode="paper" if later_only or not alternative_digital else "screen"
                    evidence=Evidence(actual_view=mode,primary_address="stable_semantic_id" if strict else "fixed_page",
                                      reviewer_observed=verified,projection_independently_observed=verified_projection,
                                      later_mode="projected" if later_only else "")
                    label,digital,native_result,projected_result=classify(evidence)
                    weight=1/(org_probability*engaged_teams[team]*doc_probability*reader_probability)
                    yield {"case":scenario,"sector":sector,"organization":f"{s}-{organization}",
                           "original_team":f"{s}-{organization}-{team}","class":kind,
                           "original_episode":f"{s}-{organization}-{c}-{episode}",
                           "original_document":f"{s}-{organization}-{c}-{document}",
                           "original_reader":f"{s}-{organization}-{team}-{reviewer}","original_version":"v1",
                           "p_organization":org_probability,"p_team":engaged_teams[team],
                           "p_document":doc_probability,"p_reader_for_document":reader_probability,"weight":weight,
                           "original_mode":label,"identifiable_projected_mode_pending_independent_evidence":
                           verified and projected and not verified_projection,"any_digital":digital,
                           "section_native":native_result,"verified_projected":projected_result,
                           "later_mode":evidence.later_mode if verified else ""}


def collapse(rows):
    orgs=defaultdict(lambda:defaultdict(lambda:[0.]*6))
    for a in rows:
        x=orgs[a["sector"],a["organization"]][a["class"]]
        w=a["weight"]
        x[0]+=w
        x[1]+=w*a["any_digital"]
        x[2]+=w*a["section_native"]
        x[3]+=w*a["verified_projected"]
        x[4]+=w*(a["original_mode"]=="unresolved_original_review")
        x[5]+=w*a["identifiable_projected_mode_pending_independent_evidence"]
    return [[orgs[sector,f"{s}-{i}"] for i in range(32)] for s,(sector,_) in enumerate(SECTORS)]


def outcomes(groups):
    scored={}
    for j,kind in enumerate(CLASSES):
        totals=[0.]*5
        for stratum,(_,mix) in zip(groups,SECTORS):
            summed=[sum(org[kind][i] for org in stratum) for i in range(6)]
            for i in range(5):
                totals[i]+=mix[j]*summed[i+1]/summed[0]
        digital,native,projected,unknown,unknown_proj=totals
        strict_possible=min(1,native+unknown)
        projection_min=projected/strict_possible if strict_possible else 0
        projection_max=(projected+unknown_proj+unknown)/strict_possible if strict_possible else 1
        scored[kind]=((digital,digital,min(1,digital+unknown)),
                      (native,native,strict_possible),
                      (projected/native if native else 0,projection_min,min(1,projection_max)))
    return scored


def replay():
    scores,decisions,examples=[],[],[]
    for scenario,inputs in SCENARIOS.items():
        raw=list(records(scenario,inputs))
        assert len({(r["class"],r["original_document"],r["original_reader"],r["original_version"]) for r in raw})==len(raw)
        groups=collapse(raw)
        rng=Random(250318)
        samples=[outcomes([rng.choices(s,k=len(s)) for s in groups]) for _ in range(499)]
        point=outcomes(groups)
        gates={}
        for kind in CLASSES:
            for i,(metric,cutoff) in enumerate((("broad_digital",.5),("section_native",.5),("projection_among_qualified_native",.1))):
                lo=sorted(res[kind][i][1] for res in samples)[24]
                hi=sorted(res[kind][i][2] for res in samples)[474]
                state="passes" if lo>=cutoff else "below" if hi<cutoff else "unresolved"
                gates[kind,metric]=state
                scores.append({"case":scenario,"class":kind,"metric":metric,"original_teams":32*6*4,
                               "original_organizations":32*6,"original_episodes_in_class":32*6*24,
                               "verified_point":round(point[kind][i][0],8),"one_sided_95_proven_lower":round(lo,8),
                               "one_sided_95_possible_upper":round(hi,8),"required_lower_bound":cutoff,"status":state})
        def both(*metrics):
            status={gates[kind,metric] for kind in CLASSES for metric in metrics}
            return "passes" if status=={"passes"} else "below" if "below" in status else "unresolved"
        decisions.append({"case":scenario,"any_digital_in_both":both("broad_digital"),
                          "section_native_in_both":both("section_native"),
                          "section_native_with_verified_projection_in_both":both("section_native","projection_among_qualified_native")})
        if scenario in {"central","series_high","both_near_half","paper_first_then_projected","counterparty_evidence_withheld"}:
            examples.extend(r for r in raw if r["organization"].endswith("-0") and int(r["original_episode"].split("-")[-1])<8)
    return {"weighted_episode_bounds":scores,"adjudication":decisions,"original_episode_examples":examples}
