"""Audit representative pest service, repeat paid households and harm outcomes."""

from dataclasses import dataclass

YEARS = (2035, 2036)
TAXA = {"roach", "mouse", "ant", "wasp"}


@dataclass(frozen=True)
class Task:
    taxon: str
    independently_confirmed_original_episodes: int
    sensitivity_lower: float
    precision_lower: float
    false_alerts_per_thirty_days_upper: float
    availability: float
    appropriate_robot_exclusion_fraction: float
    fewer_incursions_60_day_lower: float
    physical_robot_completion_fraction: float
    authorized_live_completion_fraction: float
    severe_harm_upper: float
    recurrence_30_day_upper: float
    safely_and_lawfully_qualified_original_frames: bool

    def detection(self):
        return (self.independently_confirmed_original_episodes >= 100 and self.sensitivity_lower >= .9
                and self.precision_lower >= .8 and self.false_alerts_per_thirty_days_upper <= 1
                and self.availability >= .9 and self.safely_and_lawfully_qualified_original_frames)

    def exclusion(self):
        return (self.detection() and self.appropriate_robot_exclusion_fraction >= .9
                and self.fewer_incursions_60_day_lower >= .7)

    def removal(self):
        return self.exclusion() and self.physical_robot_completion_fraction >= .9

    def nonlethal(self):
        return (self.removal() and self.authorized_live_completion_fraction >= .9
                and self.severe_harm_upper <= .01 and self.recurrence_30_day_upper <= .10)


def all_tasks(tasks, gate, *, independent_homes, metros):
    return (metros >= 3 and independent_homes >= 120
            and len(tasks) == len(TAXA) and {t.taxon for t in tasks} == TAXA
            and all(gate(t) for t in tasks))


@dataclass(frozen=True)
class HouseholdYear:
    year: int
    home: str
    metro: str
    confirmed_paid_active_months: int
    documented_separate_success_dates: int
    paid_renewal_and_eligible_full_case_audit: bool
    physical_custody_transfer_no_remote_or_human_handoff: bool


def repeat_homes(records, *, no_handoff=False):
    actual = {}
    if len({(r.year, r.home) for r in records}) != len(records):
        return 0, 0
    for year in YEARS:
        actual[year] = {r.home: r.metro for r in records if r.year == year and r.confirmed_paid_active_months >= 6
                        and r.documented_separate_success_dates >= 2 and r.paid_renewal_and_eligible_full_case_audit
                        and (not no_handoff or r.physical_custody_transfer_no_remote_or_human_handoff)}
    joined = {home for home in actual[YEARS[0]].keys() & actual[YEARS[1]].keys()
              if actual[YEARS[0]][home] == actual[YEARS[1]][home]}
    return len(joined), len({actual[YEARS[0]][home] for home in joined})
