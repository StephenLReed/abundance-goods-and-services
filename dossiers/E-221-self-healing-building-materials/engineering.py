"""Independent E-221 sizing of leakage, engineering recovery and life-cycle value."""

from itertools import product
from math import sqrt


def hydraulic_scale():
    """Idealized smooth-slit scaling for fixed pressure and fluid properties."""
    for initial, relative_width in product((.20,.30,.50),(.25,.50,.60,.75,1.0)):
        yield dict(initial_width_mm=initial, final_width_mm=round(initial*relative_width,4),
                   ideal_final_flow_relative_to_initial=round(relative_width**3,6),
                   ideal_reduction_only=round(1-relative_width**3,6))


def mechanical_recovery():
    for damaged, healed in ((60,85),(60,92),(75,90),(75,95),(95,99)):
        loss=100-damaged
        yield dict(pristine_index=100,damaged_index=damaged,healed_index=healed,
                   baseline_loss_fraction=loss/100, fraction_of_lost_property_restored=(healed-damaged)/loss,
                   clears_numeric_gate_for_one_property=loss>=10 and healed-damaged>=.8*loss)


def independent_wilson_sensitivity():
    z=1.64485362695
    for n,k,clusters,icc in ((30,29,3,0),(30,30,3,.05),(90,89,9,.05),(120,114,12,.10),(150,147,15,.05)):
        # Effective sample illustration. A field assurance analysis uses clustered independent project data.
        effective=n/(1+(n/clusters-1)*icc)
        phat=k/n
        z2=z*z
        lower=(phat+z2/(2*effective)-z*sqrt(phat*(1-phat)/effective+z2/(4*effective**2)))/(1+z2/effective)
        yield dict(raw_original_cracks=n,joint_initial_and_durable_successes=k,independent_project_blocks=clusters,
                   selected_within_project_correlation=icc,approx_effective_n=round(effective,4),
                   wilson_illustrative_lower=round(lower,6),reference_bound_clears_90_pct=lower>=.90)


def material_balance():
    for area_cm2, depth_mm in product((25,50,100),(10,15,20)):
        lost=area_cm2*depth_mm/10
        yield dict(projected_cm2=area_cm2,local_depth_mm=depth_mm,geometric_volume_cm3=lost,
                   required_bonded_restored_cm3=.9*lost)


def avoided_maintenance():
    for cost,units,risk_shift,discount in product((10000,28000),(8,12,18),(.15,.35,.65),(.03,.05,.08)):
        yield dict(affected_event_cost=cost,years_to_event=units,assumed_absolute_risk_reduction=risk_shift,
                   real_discount_rate=discount,present_avoided_event_cost=round(cost*risk_shift/(1+discount)**units,2))


def approved_forecast():
    labels=("case","enabling_weight","ordinary_sealing_pct","biological_pct","nonliving_pct","both_mechanisms_pct",
            "repeat_pct","repeat_biological_pct","installed_50_pct","safe_structural_pct","substantial_regrowth_pct",
            "external_repair_ordered_pct")
    for record in (
            ("limited",.29,43.44,12.9534,35.47717,4.99057,7.19703,2.3624,6.04230,2.6532,.04241,52.96040),
            ("central",.57,75.52,40.8562,58.72522,24.06142,28.0124,15.43788,24.3412,13.81129,.78442,23.77197),
            ("strong",.77,92.558,72.38018,71.57141,51.39359,62.62244,46.69346,56.8993,43.94635,9.72222,7.30292),
    ):
        yield dict(zip(labels,record))
