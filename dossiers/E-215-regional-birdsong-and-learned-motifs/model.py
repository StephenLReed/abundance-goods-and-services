"""Replay acoustic acceptance, recording workload and controlled search risks."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import YEARS, MotifRecord, SongYear, confirmed_singers, fixed_match, repeat_motif

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def score(cases):
    pitch = (0, 300, 700, 500, 900, 700)
    onsets = (0, .2, .4, .7, .9, 1.4)
    observed_pitch = tuple(note + 390 for note in pitch)
    observed_onsets = tuple(1.12 * note for note in onsets)
    match = fixed_match(pitch, onsets, observed_pitch, observed_onsets)
    for c in cases:
        years = tuple(SongYear(y, 2, 35, 10, c["balanced_accuracy"], bool(c["archive_reach_verified"]),
                               int(c["changed_territories"]), c["delta_vs_archive"], c["variant_share"],
                               bool(c["transition_verified"]), int(c["dual_episodes"]), int(c["dual_birds"]))
                      for y in YEARS)
        records = tuple(MotifRecord(y, str(i), str(dawn), True, match, True)
                        for y, i, dawn in product(YEARS, range(int(c["confirmed_motif_birds"])), range(2)))
        repeats = repeat_motif(records, same_site_and_frozen_candidate=True, annual_controls_pass=True,
                              legal_source_authorized_and_exposure_verified=True)
        dialect = all(p.dialect() for p in years)
        yield dict(case=c["case"], heldout_regional_dialect=dialect, new_structure=all(p.change() for p in years),
                   sustained_spread=all(p.spread() for p in years), concurrent_nonharmonic=all(p.dual_tones() for p in years),
                   single_confirmed_any_year=any(confirmed_singers(records, y) for y in YEARS),
                   recurring_free_living_motif=repeats,
                   ordered_native_chorus=dialect and not repeats and c["absence_detection_power"] >= .90)


def field_sensitivity():
    for dawns, probability, searches, template_error in product((8, 12, 20, 30), (.10, .15, .25), (1000, 10000), (.00001, .0001)):
        missed = (1 - probability) ** dawns
        expected_false = searches * template_error
        yield dict(per_territory_dawn_sessions=dawns, site_year_recorder_hours=round(2 * 30 * dawns * 1.5),
                   assumed_independent_detection_per_dawn=probability, chance_zero=round(missed, 5),
                   chance_fewer_than_two=round(missed + dawns * probability * (1 - probability) ** (dawns - 1), 5),
                   independent_template_comparisons=searches, hypothesis_independent_match_rate=template_error,
                   expected_false_hits=round(expected_false, 5),
                   chance_at_least_one_false_hit=round(1 - (1 - template_error) ** searches, 5))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    cases = load("cases.csv")
    write_rows(out / "qualification.csv", list(score(cases)))
    write_rows(out / "field_and_false_match.csv", list(field_sensitivity()))
    replay_annual_service_offers(load("offers.csv"), cases, out)
