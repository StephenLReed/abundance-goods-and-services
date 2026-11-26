"""Starter E-219 balances for soil volume, river loads and waste disposal."""

from itertools import product


LITRES_PER_US_GALLON=3.785411784
SQUARE_FEET_PER_ACRE=43560
CUBIC_FEET_PER_CUBIC_YARD=27


def soil_quantity():
    for acres, depth in product((3.5,10,12,18),(.5,1,1.5)):
        yield dict(footprint_acres=acres, declared_treatment_depth_ft=depth,
                   geometric_treated_cubic_yards=round(acres*SQUARE_FEET_PER_ACRE*depth/CUBIC_FEET_PER_CUBIC_YARD,3))


def watershed_load():
    for million_gallons_per_day, mg_per_litre, net_efficacy in product((5,10,25),(1,2,4),(.2,.5,.77)):
        load=million_gallons_per_day*LITRES_PER_US_GALLON*mg_per_litre*365/1000
        yield dict(average_flow_million_US_gallons_per_day=million_gallons_per_day,
                   illustrative_flow_weighted_mg_per_litre=mg_per_litre, annual_target_load_metric_t=round(load,5),
                   required_reduced_metric_t_at_30pct=round(load*.30,5),
                   selected_effect_on_contacted_mass=net_efficacy,
                   fraction_of_annual_load_to_contact=.3/net_efficacy,
                   arithmetically_possible=net_efficacy>=.3)


def matched_waste():
    for wet_input, baseline, actual, analysis_dry_share, actual_dry in (
            (10000,2500,2000,.50,900),(10000,1500,1800,.50,850),
            (12500,2500,1850,.50,1450),(12500,2500,1850,.50,870)):
        reference_dry=baseline*analysis_dry_share
        yield dict(original_wet_us_short_tons=wet_input, comparably_normalized_baseline_disposal=baseline,
                   comparably_normalized_actual_disposal=actual, net_disposal_point_reduction=round((baseline-actual)/baseline,4),
                   declared_reference_dry_residue=reference_dry, baseline_matched_actual_dry_residue=actual_dry,
                   passes_two_point_checks=(wet_input>=10000 and (baseline-actual)/baseline>=.20 and actual_dry<reference_dry))


def approved_forecast():
    fields = ("case", "enabling_weight", "soil_managed_pct", "river_managed_pct", "waste_managed_pct",
              "managed_any_pct", "managed_all_pct", "soil_open_pct", "river_open_pct", "waste_open_pct",
              "open_any_pct", "open_all_pct", "open_cost_uptime_pct", "contained_ordered_pct",
              "no_mote_ordered_pct", "open_all_dependence_high_pct", "open_any_dependence_low_pct",
              "open_any_dependence_high_pct")
    for row in (
        ("limited",.29,69.51,51.67,91.03,98.39052,33.91162,1.01611,1.79774,2.34736,5.02937,.00139,
         1.13126,15.79260,43.08920,1.01611,2.34736,5.16121),
        ("central",.53,86.48,73.31,96.773,99.76528,62.74962,4.39638,8.03545,7.56672,18.22216,.05937,
         6.92734,31.23,68.26201,4.39638,8.35430,19.99855),
        ("strong",.76,96.32,91.2,99.124,99.98582,87.43654,17.87296,29.82240,26.52264,54.74354,2.11282,
         32.97351,26.67127,86.75351,17.87296,29.97228,74.21800),
    ):
        yield dict(zip(fields,row))
