"""Original encounter and fixture overlap checks for independent hearing pathways."""

from dataclasses import dataclass
from datetime import timedelta

from acceptance import Offering, YEAR
from acceptance import Validation as OriginalResultValidation


ACOUSTIC_PROBES = frozenset(("calibration", "background_bands", "device_fit", "user_input",
                             "no_response", "transient_noise", "attempted_bypass", "privacy", "consent"))


@dataclass(frozen=True)
class HearingValidation:
    original_results: OriginalResultValidation
    tested_scope: str
    frozen_language_and_cutoff: bool = False
    fitted_or_position_scope: bool = True

    def passes(self, scope=None):
        scope = self.tested_scope if scope is None else scope
        results = self.original_results
        if not (self.tested_scope == scope and self.fitted_or_position_scope):
            return False
        if scope != "room":
            return results.passes()
        m = results.metrics()
        return (self.frozen_language_and_cutoff and results.independent_sample and results.masked_reference
                and results.scope_prespecified and results.threshold_coverage and m["decisive_first"]>=.90
                and min(m["sensitivity"],m["specificity"])>=.85
                and min(m["sensitivity_lower"],m["specificity_lower"])>=.75)


@dataclass(frozen=True)
class AcousticOffering:
    operations: Offering
    validation: HearingValidation
    conditions: frozenset[str]
    installed_and_controls_test: bool
    ear_specific: bool
    attached_or_worn: bool
    exposure_enforced: bool
    same_fixture_ids: tuple[tuple[str, str], ...]
    classified_binaural: bool = False

    def passes(self, scope, blocks):
        o = self.operations
        mirror = scope in {"paired","no_worn","room"}
        if not (o.passed(scope,blocks) and self.validation.passes(scope)
                and ACOUSTIC_PROBES <= self.conditions and self.exposure_enforced):
            return False
        if mirror and not self.installed_and_controls_test:
            return False
        if scope == "room":
            return self.classified_binaural and not self.ear_specific
        return self.ear_specific and (scope != "no_worn" or not self.attached_or_worn)


def window(start):
    blocks=tuple((start+timedelta(days=i*30),start+timedelta(days=(i+1)*30)) for i in range(3))
    return blocks if start.year==YEAR and (blocks[-1][1]-timedelta(days=1)).year==YEAR else ()


def qualified(offers, scope, start):
    blocks=window(start)
    ids=[h.identifier for p in offers for h in p.operations.homes]
    if not blocks or len(ids)!=len(set(ids)):
        return ()
    passing=tuple(p for p in offers if p.passes(scope,blocks))
    operators={p.operations.operator for p in passing}
    homes=sum(h.passed(blocks) for p in passing for h in p.operations.homes)
    return passing if len(operators)>=2 and homes>=5 else ()


def same_mirrors(hearing, vision, start, vision_serials):
    """Count a common passing home, operator and installed mirror serial once."""
    blocks=window(start)
    if not blocks or not hearing or not vision:
        return ()
    by_provider={(provider,home):serial for provider,home,serial in vision_serials}
    eyes={(v.operator,h.identifier):by_provider.get((v.operator,h.identifier))
          for v in vision for h in v.homes if h.passed(blocks)}
    both=set()
    for offer in hearing:
        o=offer.operations
        sounds={h.identifier for h in o.homes if h.passed(blocks)}
        for home,serial in offer.same_fixture_ids:
            key=(o.operator,home)
            if home in sounds and serial and eyes.get(key)==serial:
                both.add(key)
    return tuple(sorted(both)) if len(both)>=5 and len({p for p,h in both})>=2 else ()
