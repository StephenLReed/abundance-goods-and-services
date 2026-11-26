"""Replay civil animal transport engineering examples and the approved forecast."""

from itertools import product


FORECAST = (
    ("constrained", .0288, .00922, .00396, .00525, .00174, .00010, .00040, .40958),
    ("central", .12960, .06350, .04001, .02350, .02721, .00490, .01000, .61711),
    ("fast", .36400, .25480, .20894, .04586, .17968, .06828, .10238, .64210),
)


def original_forecast():
    for case, gate, complete, welfare, missing, equipment, patch, repeat, earth in FORECAST:
        yield dict(case=case, approval=gate, verified_completion=complete, documented_welfare=welfare,
                   completed_welfare_adverse_or_missing=missing, supported_equipment=equipment,
                   supported_with_patch_upper_bound_for_exact_kit=patch, welfare_repeat=repeat,
                   ordered_earth_care=earth)


def restraint_and_contact():
    for mass, gce, speed in product((10, 20, 30), (3, 4), (.1, .25, .5)):
        energy = .5 * mass * speed**2
        yield dict(dog_kg=mass, equivalent_g=gce, illustrative_quasistatic_load_N=round(mass*9.80665*gce, 4),
                   illustrative_drift_speed_mps=speed, drift_momentum_Ns=mass*speed, drift_energy_J=energy,
                   mean_arrest_force_N_over_5cm=round(energy/.05, 4),
                   start_speed_after_10Ns_push_with_80kg_handler_mps=round(10/(mass+80), 5),
                   constant_net_force_mN_for_1m_in_120s_from_rest=round(2000*mass/120**2, 6))


def welfare_evidence_limits():
    for n in (1, 2, 3, 10, 59):
        yield dict(zero_observed_adverse_missions=n, upper_95pct_per_mission_binomial=round(1-.05**(1/n), 5))
