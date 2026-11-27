"""Planning arithmetic for coverage evidence, measurement precision and original duration."""

from itertools import product
from math import ceil, sqrt
from statistics import NormalDist, median


def lab_calibration():
    for test_area, test_density in product((400,850,1500,2100),(1.7,2.0,2.3)):
        yield dict(illustrative_calibration_area_cm2=test_area,illustrative_controlled_mass_density_mg_cm2=test_density,
                   representative_calibration_mass_g=round(test_area*test_density/1000,6))


def placement_inference():
    z = NormalDist().inv_cdf(.95)
    z80 = NormalDist().inv_cdf(.80)
    for true_delta, sd, planned_count, design_effect in product((-.04,-.025,0,.02),(.12,.20,.28),(80,160,320,640),(1,1.4,2)):
        lower=true_delta-z*sd*sqrt(design_effect/planned_count)
        planning_n=ceil(((z+z80)*sd)**2*design_effect/(true_delta+.05)**2)
        yield dict(assumed_paired_fraction_difference=true_delta,assumed_sd_in_paired_differences=sd,
                   original_pair_count=planned_count,assumed_variance_multiplier=design_effect,
                   placement_lower95_sensitivity=round(lower,6),meets_assumed_five_point_margin=lower>=-.05,
                   count_for_80pct_directional_power=planning_n)


def duration():
    for median_if_no_recovery, retries, abandon in product((68,84,104,119),(0,2,4,6),(0,1,2)):
        base=[max(1,median_if_no_recovery-35+int(i*70/19)) for i in range(20)]
        corrected = [value + 35*((7*i+5)%20 < retries) for i,value in enumerate(base)]
        measured = median(value if (3*i+2)%20>=abandon else float("inf") for i,value in enumerate(corrected))
        yield dict(fast_path_center_seconds=median_if_no_recovery,recoveries_of_20=retries,withdrawals_of_20=abandon,
                   all_original_inclusive_median_seconds=measured,satisfies_two_minute_median=measured<=120)
