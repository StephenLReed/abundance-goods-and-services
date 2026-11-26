"""Test supply, exposure transfer, adoption and forecast thresholds."""

from itertools import product
from math import ceil


def forecast():
    keys=("case","favorable_weight","qualified_either_pct","ten_thousand_pct","one_pct_stock_pct","five_pct_stock_pct",
          "five_pct_cats_pct","five_pct_dogs_pct","both_common_pct","either_dependence_low_pct",
          "either_dependence_high_pct","existing_pet_early_ordered_pct","existing_pet_five_pct_ordered_pct","ten_pct_stock_pct")
    for values in (
        ("limited",.26,21.79320,9.35377,2.70654,.66804,.53687,.13305,.00189,.53687,.66992,28.72564,4.49399,.22823),
        ("central",.51,55.65100,37.25974,18.08866,6.76902,5.10856,1.81082,.15037,5.10856,6.91938,51.66995,17.83729,3.20439),
        ("strong",.76,86.22720,76.06553,56.90748,34.69115,25.02741,14.00582,4.34208,25.02741,39.03323,51.48716,29.78715,22.05771)):
        yield dict(zip(keys,values))


def exposure_source():
    for cut,share in product((.25,.47,.70),(.35,.50,.6383,.75,.90)):
        yield dict(component_source_decline=cut,affected_share_of_original_airborne_load=share,
                   simplified_total_decline=round(cut*share,5),
                   needed_baseline_source_share_for_30pct=round(.30/cut,5))


def source_stock():
    for species,homes in (("cat",46000000),("dog",58900000)):
        for target in (.01,.05,.053,.10):
            yield dict(species=species,reference_species_households=homes,target_share=target,
                       target_qualified_active_households=round(homes*target))


def distribution():
    for turnover,start,target,window in product((.08,.12,.18),(.001,.01),(.01,.05,.053,.10),(6,7)):
        retained=(1-turnover)**window
        q=max(0,(target-start*retained)/(1-retained))
        for species,homes in (("cat",46000000),("dog",58900000)):
            yield dict(species=species,starting_stock_share=start,target_share=target,years=window,annual_turnover=turnover,
                       qualifying_share_of_new_placements=round(q,7),
                       annual_qualified_new_households_required=ceil(q*turnover*homes))


def measurement_sizing():
    # Normal reference sizing for independent units and a real gap over the minimum.
    for target,assumed,sd,design_effect in ((.30,.42,.45,1),(.30,.42,.45,1.5),(.20,.32,.40,1.5),(.20,.25,.40,1.5)):
        n=2*((1.644854+.841621)*sd/(assumed-target))**2
        yield dict(min_lower95_threshold=target,assumed_true_mean_difference=assumed,selected_common_sd=sd,
                   selected_design_effect=design_effect,approx_independent_units_per_arm=ceil(n*design_effect),
                   recruit_per_arm_allowing_15pct_unavailable=ceil(n*design_effect/.85))
