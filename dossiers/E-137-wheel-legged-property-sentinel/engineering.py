"""Illustrative inspection-system balance, duty cycle, labor and production cost."""

from math import ceil, log2


def stability():
    for setup,mass,center_height,lateral_offset in (("low",60,.35,0),("crown",60,.475,0),
                                                    ("crown_with_payload",64,.4953125,.05)):
        for halfspan in (.23,.30,.37):
            yield dict(setup=setup,mass_kg=mass,cg_height_m=center_height,cg_lateral_shift_m=lateral_offset,
                       support_half_width_m=halfspan,quasi_static_ideal_tip_m_per_s2=round(
                           9.81*(halfspan-lateral_offset)/center_height,3))


def review_load():
    for prevalence in (.005,.01,.04):
        for false in (.008,.02,.06):
            true=500*prevalence*.92
            all_alerts=true+500*(1-prevalence)*false
            yield dict(observed_windows=500,field_prevalence=prevalence,sensitivity=.92,false_positive_rate=false,
                       reviews=round(all_alerts,2),true_share=round(true/all_alerts,4),
                       minutes_per_shift=round(all_alerts*3,2),cost_per_shift_at_32_per_hour=round(all_alerts*.05*32,2))


def duty():
    for active,dock,other in ((1.8,.8,.90),(1.8,.8,.72),(2.5,.7,.92),(2.5,.7,.60)):
        available=active/(active+dock)*other
        yield dict(active_hours_per_cycle=active,dock_hours_per_cycle=dock,other_availability_fraction=other,
                   usable_hours_per_unit=round(available*24,2),units_for_nominal_24h=ceil(1/available))


def fixture_build():
    programs=(("flat",14000,7500,.92),("wheel_crown",25600,14500,.91),("full",44000,26500,.90))
    for kind,scalable,other,learning in programs:
        for lifetime in (100,200,500,1000,4000,12000):
            power=log2(lifetime/100)
            automated=scalable*learning**power+other
            yield dict(offer=kind,cumulative_units=lifetime,variable_at_100=scalable,initial_other=other,
                       learning_factor=learning,proposed_robot_assisted_build=round(automated),
                       proposed_staffed_build=round(automated+scalable*.17))
