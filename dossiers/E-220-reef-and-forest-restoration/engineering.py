"""Exact forecast replay and ecological thresholds kept distinct from planning."""

from itertools import product


def approved_forecasts():
    keys=("case","enabling_weight","reef_pct","forest_pct","any_assisted_pct","joint_pct","paid_joint_pct",
          "joint_ten_year_disturbance_pct","matched_stewardship_ordered_pct","joint_dependence_low_pct","joint_dependence_high_pct")
    for row in (
        ("limited",.25,20.5,43.5,53.62,10.38,6.23752,1.91400,33.91885,1.5,20.5),
        ("central",.54,46.68,69.74,80.63120,35.78880,28.95086,12.67718,35.23237,27,46.68),
        ("strong",.75,71,88.75,94.48750,65.26250,60.30550,36.23862,23.73588,59.75,71),
    ):
        yield dict(zip(keys,row))


def reef_stresses():
    for hectares,increment_before,relative_loss in product((1,1.25,2.2),(5,8,10),(.1,.25,.41,.65)):
        retained=increment_before*(1-relative_loss)
        yield dict(registered_hectares=hectares,nominal_cover_added_points_before_disturbance=increment_before,
                   assumed_relative_loss_of_incremental_live_area=relative_loss,
                   retained_cover_added_points=round(retained,5),
                   retained_incremental_live_square_metres=round(hectares*10000*retained/100,4),
                   minimum_pre_shock_cover_points_to_retain_5=round(5/(1-relative_loss),5),
                   clears_cover_only=retained>=5)


def forest_rates():
    for comparator,year in product((-.3,0,.6,1.2,1.7),(4,5)):
        base=comparator*year
        required=max(5,base*1.2 if comparator>0 else base+5)
        yield dict(control_points_per_year=comparator,year=year,illustrative_cumulative_control_gain=round(base,5),
                   required_assisted_points_at_time=round(required,5),required_average_assisted_points_per_year=round(required/year,6))
