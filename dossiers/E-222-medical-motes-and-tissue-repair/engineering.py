"""Approved E-222 forecast and transparent evidence and capacity checks."""

from itertools import product


def approved_forecasts():
    keys=("case","preclinical_pct","human_feasibility_pct","comparative_benefit_pct","authorized_pct",
          "direct_authorized_pct","direct_untethered_authorized_pct","routine_pct","routine_strict_pct",
          "three_organ_pct","tethered_ordered_pct","local_tissue_care_ordered_pct","manual_ordered_pct")
    for values in (
        ("limited",70.57920,30.32053,10.16078,6.90949,2.54348,1.04082,2.54804,.45557,.04501,56.96385,30.53304,8.38314),
        ("central",85.90520,49.59439,21.21678,15.85169,6.8283,2.94155,6.90398,1.33057,.12075,65.03859,22.55553,4.85261),
        ("strong",93.52240,66.43961,34.87585,28.06826,14.76154,8.01098,14.44825,4.13125,.495,66.93055,16.02631,2.37317),
    ):
        yield dict(zip(keys,values))


def original_timing():
    for year,w,a,not_a,r,not_r,u,not_u,t,not_t in (
        (2028,.04,35.66026,15.02633,20.11980,6.35332,5.48558,1.15744,.80702,.09215),
        (2030,.17,28.54406,13.25205,14.82097,5.28243,3.69606,.84607,.44552,.05423),
        (2032,.31,23.64612,12.34985,11.55043,4.81644,2.66264,.7321,.29174,.04393),
    ):
        yield dict(E037_attained_by=year,attainment_weight=w,authorization_given_pct=a,authorization_complement_pct=not_a,
                   routine_given_pct=r,routine_complement_pct=not_r,strict_given_pct=u,strict_complement_pct=not_u,
                   three_organ_given_pct=t,three_organ_complement_pct=not_t)


def numerical_checks():
    for n in (20,30,100,300,1000,3000):
        yield dict(independent_original_patients=n,zero_events_one_sided95_upper=round(1-.05**(1/n),6))


def site_capacity():
    for centers,months,preacceptance in product((8,10,12,16),(4,6,9,12),(.75,.88)):
        rate=1000/max(1,centers)/months/preacceptance
        yield dict(independent_centers=centers,eligible_months_after_both_gates=months,
                   assumed_indicated_paid_conversion=preacceptance,needed_bookings_per_center_month=round(rate,3),
                   center_floor_possible=centers>=10)


def procurement():
    for premium,event_delta in product((1000,3000,5000),(.02,.05,.10)):
        yield dict(incremental_procedure_cost=premium,assumed_absolute_costly_event_reduction=event_delta,
                   break_even_mean_avoided_event_value=round(premium/event_delta,2))
