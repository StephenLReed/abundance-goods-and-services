"""Synthetic two-stage audit of recent loss and verified use by original adults."""

from collections import defaultdict
from random import Random

REGION_WEIGHTS = (.117, .123, .134, .117, .118, .132, .133, .126)
CASES = {
    "base": (.0022, .0014, .002),
    "central": (.0088, .0028, .004),
    "series_high": (.028, .0028, .004),
    "near_one_percent": (.0109, .004, .005),
    "coverage_missing": (.0109, .008, .035),
    "vanity_subscriptions": (.003, .0035, .004),
}


def adults(case, bereaved_share):
    target, eligibility_gap, audit_gap = CASES[case]
    rng = Random(61892)
    for region, rw in enumerate(REGION_WEIGHTS):
        for cluster in range(12):
            shift = rng.uniform(-.21, .21)
            for i in range(400):
                loss = rng.random() < bereaved_share + shift * .18
                valid = rng.random() < target * (1 + shift)
                claim = rng.random() < (.96 if valid else .18 if case == "vanity_subscriptions" else .017)
                loss_status = "unresolved" if rng.random() < eligibility_gap else "recent_close_relative" if loss else "ineligible"
                report = "claims" if claim else "negative"
                chance = .96 if claim else .69
                selected = rng.random() < chance
                available = selected and rng.random() >= audit_gap
                proof = ""
                if loss_status == "recent_close_relative" and selected:
                    proof = "unresolved" if not available else "qualifies" if valid else "noncase"
                yield {"case": case, "original": f"adult-{region}-{cluster}-{i}", "region": region,
                       "cluster": cluster, "weight": rw / 4800, "eligibility": loss_status, "preliminary": report,
                       "audit_probability": chance, "audit_selected": selected, "evidence": proof}


def grouped(raw):
    groups = defaultdict(lambda: defaultdict(float))
    for r in raw:
        group = groups[r["region"], r["cluster"]]
        w = r["weight"]
        group[r["eligibility"]] += w
        if r["eligibility"] == "recent_close_relative":
            pre = r["preliminary"]
            group[pre, "original"] += w
            if r["audit_selected"]:
                adjusted = w / r["audit_probability"]
                group[pre, "audited"] += adjusted
                group[pre, "verified"] += adjusted * (r["evidence"] == "qualifies")
                group[pre, "unresolved"] += adjusted * (r["evidence"] == "unresolved")
    return [[groups[s,p] for p in range(12)] for s in range(len(REGION_WEIGHTS))]


def estimate(regions):
    known_loss = unknown_loss = verified = use_missing = claimed = 0.
    for clusters in regions:
        counts = defaultdict(float)
        for cluster in clusters:
            for k,v in cluster.items():
                counts[k] += v
        known_loss += counts["recent_close_relative"]
        unknown_loss += counts["unresolved"]
        claimed += counts["claims", "original"]
        for pre in ("claims", "negative"):
            n = counts[pre, "original"]
            audited = counts[pre, "audited"]
            if not audited:
                use_missing += n
            else:
                verified += n * counts[pre, "verified"] / audited
                use_missing += n * counts[pre, "unresolved"] / audited
    denom = known_loss + unknown_loss
    return (verified / known_loss, verified / denom, min(1., (verified + use_missing + unknown_loss) / denom),
            known_loss, unknown_loss, use_missing / known_loss, claimed / known_loss)


def replay(bereaved_share):
    rows, band = [], []
    for name in CASES:
        sample = list(adults(name, bereaved_share))
        groups = grouped(sample)
        point, _, _, loss, unknown, gap, claim = estimate(groups)
        rng = Random(9231)
        replications = [estimate([rng.choices(cluster, k=len(cluster)) for cluster in groups]) for _ in range(399)]
        lower = sorted(r[1] for r in replications)[19]
        upper = sorted(r[2] for r in replications)[379]
        result = "passed" if lower >= .01 else "below" if upper < .01 else "unresolved"
        band.append({"case": name, "original_us_adults": len(sample), "known_loss_share": round(loss, 7),
                     "loss_eligibility_unresolved": round(unknown, 7), "claims_among_known_eligible": round(claim, 7),
                     "verified_rate_among_known_eligible": round(point, 7), "use_unresolved_among_known_eligible": round(gap, 7),
                     "lower_one_sided_95": round(lower, 7), "upper_one_sided_95": round(upper, 7), "one_percent_reach": result})
        if name in {"central", "series_high", "coverage_missing"}:
            rows.extend(r for r in sample if r["cluster"] == 0 and int(r["original"].split("-")[-1]) < 100)
    return {"national_reach": band, "original_adults": rows}
