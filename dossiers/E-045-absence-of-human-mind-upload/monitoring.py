"""Separate deterministic search readiness from synthetic discovery stress tests."""

from collections import defaultdict
from random import Random

# Design frame for potential verification partners, with overlapping publication feeds deduplicated.
REGIONS = {
    "US": (260, 52, 104, 195),
    "Canada_Oceania": (85, 19, 41, 73),
    "Europe": (225, 36, 111, 187),
    "Asia_except_Middle_East": (250, 34, 111, 197),
    "Latin_America": (72, 14, 33, 58),
    "Middle_East_and_Africa": (88, 15, 40, 80),
}
CASES = {
    "base": (1, .78, .70, .52, .72),
    "central": (2, .92, .86, .70, .89),
    "series_high": (3, .97, .95, .89, .96),
    "common_mode_feed_gap": (3, .72, .93, .89, .78),
    "public_language_gap": (3, .94, .90, .89, .90),
}


def coverage_replay():
    diagnostics, summary = [], []
    for name,(index,visibility,literature,registries,translation) in CASES.items():
        rng = Random(9242)
        totals = {event:defaultdict(int) for event in ("public_discoverable","private_only")}
        for region, spec in REGIONS.items():
            total, signed = spec[0], spec[index]
            supported_lang = translation if not (name == "public_language_gap" and region in {"Asia_except_Middle_East","Latin_America"}) else .34
            complete_reporting = round(signed * (.96 if name in {"series_high","public_language_gap"} else .90))
            found = {event:defaultdict(int) for event in totals}
            for i in range(1000):
                visible = rng.random() < visibility
                lang = rng.random() < supported_lang
                in_network = rng.random() < complete_reporting / total
                paper = rng.random() < literature and visible and lang
                registry = rng.random() < registries and visible and lang
                institutional = in_network and rng.random() < .89
                independent_tip = rng.random() < .19
                for route, works in (("literature",paper),("registry",registry),("partner",institutional),
                                     ("tip",independent_tip),("unique_detected",paper or registry or institutional or independent_tip)):
                    found["public_discoverable"][route] += works
                # A completely inaccessible claim is outside ascertainment, even if a rumor exists.
                found["private_only"]["tip"] += independent_tip
            for kind, counts in found.items():
                for key, value in counts.items():
                    totals[kind][key] += value
                diagnostics.append({"case":name,"region":region,"public_status":kind,"opportunity_frame":total,
                                    "signed_partners":signed,"partners_with_usable_quarterly_reporting":complete_reporting,
                                    "usable_translation_probability_input":supported_lang,"seeded_assertions":1000,
                                    **{k:counts[k] for k in ("literature","registry","partner","tip","unique_detected")}})
        public_regions = [r for r in diagnostics if r["case"] == name and r["public_status"] == "public_discoverable"]
        worst_region = min(r["unique_detected"]/r["seeded_assertions"] for r in public_regions)
        worst_reporting = min(r["partners_with_usable_quarterly_reporting"]/r["signed_partners"] for r in public_regions)
        for kind, counts in totals.items():
            summary.append({"case":name,"synthetic_status":kind,"seeded_assertions":6000,
                            "distinct_discoveries_after_route_deduplication":counts["unique_detected"],
                            "synthetic_detection_share":round(counts["unique_detected"]/6000,6),
                            "worst_region_public_sentinel_detection":round(worst_region,6) if kind=="public_discoverable" else "",
                            "worst_region_partner_quarterly_reporting":round(worst_reporting,6) if kind=="public_discoverable" else "",
                            "illustrative_public_coverage_readiness":worst_region>=.92 and worst_reporting>=.90 if kind=="public_discoverable" else "",
                            "reports_absence_of_discoverable_verified_counterexample_only":True})
    return {"coverage_diagnostics":diagnostics,"coverage_summary":summary}


def public_assessment(candidate_dispositions, reporting_ready, evidentiary_window_closed):
    """A proven counterexample outweighs any missing coverage elsewhere."""
    if "passed" in candidate_dispositions:
        return "verified_counterexample"
    if not evidentiary_window_closed or not reporting_ready or "credible_unresolved" in candidate_dispositions:
        return "inconclusive"
    return "no_publicly_verified_counterexample_found"


def assessment_examples():
    for case, candidates, covered, closed, expected in (
        ("one_independent_worldwide_verified_case",("passed","credible_unresolved"),False,True,"verified_counterexample"),
        ("all_public_claims_resolved_without_positive_case",("failed","failed","out_of_scope_rumor"),True,True,"no_publicly_verified_counterexample_found"),
        ("sealed_private_rumor_only",("out_of_scope_rumor",),True,True,"no_publicly_verified_counterexample_found"),
        ("credible_registered_result_has_unreleased_evidence",("failed","credible_unresolved"),True,True,"inconclusive"),
        ("search_lapse_or_uncovered_language",("failed",),False,True,"inconclusive"),
        ("before_september_2038",("failed",),True,False,"inconclusive"),
    ):
        result=public_assessment(candidates,covered,closed)
        assert result==expected
        yield {"fixture":case,"candidate_dispositions":"|".join(candidates),"adequate_discovery_and_reporting_gate":covered,
               "evidentiary_window_closed":closed,"public_disposition":result}
