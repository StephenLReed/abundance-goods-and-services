"""Resolve sustained individual restoration with E-216 age and function evidence."""

from dataclasses import dataclass
from datetime import date
import importlib.util
from pathlib import Path
import sys


def load_reference():
    path = Path(__file__).resolve().parent.parent / "E-216-long-lived-functional-dogs" / "acceptance.py"
    name = "e216_canine_age_and_function"
    spec = importlib.util.spec_from_file_location(name, path)
    reference = importlib.util.module_from_spec(spec)
    sys.modules[name] = reference
    spec.loader.exec_module(reference)
    return reference


reference = load_reference()


@dataclass(frozen=True)
class Restoration:
    identity: reference.Identity
    before_first: reference.Function
    before_second: reference.Function
    care_began: date
    after_first: reference.Function
    after_second: reference.Function
    evidence_date: date
    sustained_age_associated_deterioration_diagnosed: bool
    acute_condition_or_temporary_analgesia_primary_explanation: bool
    independently_overseen_lawful_veterinary_care: bool
    concurrent_care_accommodations_and_learning_documented: bool
    change_beyond_original_repeat_variability_and_clinically_matched_recovery: bool

    def outcomes(self):
        days = (self.before_first.assessed_day, self.before_second.assessed_day, self.after_first.assessed_day,
                self.after_second.assessed_day)
        tests = (self.before_first, self.before_second, self.after_first, self.after_second)
        admissible_cases = all(test.dog_id == self.identity.dog_id and test.interpretable() for test in tests)
        one_protocol = len({test.protocol_id for test in tests}) == 1
        observed_and_age_qualified = (reference.START <= days[3] <= reference.END
                                      and days[3] <= min(self.identity.evidence_date, self.evidence_date)
                                      and self.evidence_date <= reference.EVIDENCE_CUTOFF
                                      and self.identity.age_at_least(30, days[3]))
        age_related_change = (self.sustained_age_associated_deterioration_diagnosed
                              and not self.acute_condition_or_temporary_analgesia_primary_explanation
                              and self.independently_overseen_lawful_veterinary_care
                              and self.concurrent_care_accommodations_and_learning_documented
                              and self.change_beyond_original_repeat_variability_and_clinically_matched_recovery)
        ordered = (days[0] < days[1] < self.care_began < days[2]
                   and (days[1]-days[0]).days >= 30)
        prior_impairment = all(sum(p < 10 for p in test.percentiles.values()) >= 2 for test in tests[:2])
        durable_after = reference.function_pair(self.after_first, self.after_second)
        core = all((admissible_cases, one_protocol, observed_and_age_qualified, age_related_change,
                    ordered, prior_impairment, durable_after))
        retained = reference.Individual(self.identity, days[3], core, self.after_first, self.after_second)
        return dict(restoration_at_30=core, restoration_at_34=core and retained.retained_function(minimum_age=34),
                    earlier_decline_verified=admissible_cases and one_protocol and ordered and prior_impairment,
                    sustained_followups_verified=durable_after)
