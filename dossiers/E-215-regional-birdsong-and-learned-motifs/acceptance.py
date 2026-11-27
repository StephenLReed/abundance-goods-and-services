"""Separate regional song, authorized fixed motif and staged soundtrack."""

from dataclasses import dataclass

YEARS = (2035, 2036)


def fixed_match(reference_pitch, reference_onsets, observed_pitch, observed_onsets):
    """Pitch in cents and time in seconds on one complete six-note excerpt."""
    if any(len(series) != 6 for series in (reference_pitch, reference_onsets, observed_pitch, observed_onsets)):
        return False
    source_gaps = [y - x for x, y in zip(reference_onsets, reference_onsets[1:])]
    seen_gaps = [y - x for x, y in zip(observed_onsets, observed_onsets[1:])]
    if min(*source_gaps, *seen_gaps) <= 0:
        return False
    scale = sum(seen_gaps) / sum(source_gaps)
    note_offset = sum(b - a for a, b in zip(reference_pitch, observed_pitch)) / 6
    source_steps = [y - x for x, y in zip(reference_pitch, reference_pitch[1:])]
    seen_steps = [y - x for x, y in zip(observed_pitch, observed_pitch[1:])]
    return (.65 <= scale <= 1.35 and abs(note_offset) <= 1200
            and all(abs(a - b) <= 100 for a, b in zip(source_steps, seen_steps))
            and all(.8 <= (seen / seen_gaps[0]) / (source / source_gaps[0]) <= 1.2
                    for source, seen in zip(source_gaps[1:], seen_gaps[1:])))


@dataclass(frozen=True)
class SongYear:
    year: int
    valid_regions: int
    min_original_territories: int
    min_dawn_visits: int
    heldout_balanced_accuracy: float
    archived_species_noise_and_terrains_matched: bool
    qualifying_new_territories: int
    change_vs_archive: float
    variant_eligible_share: float
    independent_transition_evidence: bool
    validated_concurrent_episodes: int
    verified_concurrent_singers: int

    def dialect(self):
        return (self.valid_regions >= 2 and self.min_original_territories >= 30 and self.min_dawn_visits >= 8
                and .75 <= self.heldout_balanced_accuracy <= 1 and self.archived_species_noise_and_terrains_matched)

    def change(self):
        return self.dialect() and self.qualifying_new_territories >= 5 and self.change_vs_archive >= .10

    def spread(self):
        return self.change() and .20 <= self.variant_eligible_share <= 1 and self.independent_transition_evidence

    def dual_tones(self):
        return self.change() and self.validated_concurrent_episodes >= 20 and self.verified_concurrent_singers >= 5


@dataclass(frozen=True)
class MotifRecord:
    year: int
    bird: str
    dawn: str
    verified_wild_localized_mockingbird: bool
    frozen_match: bool
    eligible_hidden_validation_window: bool


def confirmed_singers(records, year):
    birds = {}
    for record in records:
        if (record.year == year and record.verified_wild_localized_mockingbird
                and record.frozen_match and record.eligible_hidden_validation_window):
            birds.setdefault(record.bird, set()).add(record.dawn)
    return {bird for bird, dawns in birds.items() if len(dawns) >= 2}


def repeat_motif(records, *, same_site_and_frozen_candidate, annual_controls_pass,
                 legal_source_authorized_and_exposure_verified):
    return (same_site_and_frozen_candidate and annual_controls_pass and legal_source_authorized_and_exposure_verified
            and all(len(confirmed_singers(records, year)) >= 3 for year in YEARS))
