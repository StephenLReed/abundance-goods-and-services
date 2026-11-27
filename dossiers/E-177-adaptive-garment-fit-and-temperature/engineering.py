"""Replay loaded geometry, battery availability and manufacturing capacity assumptions."""

from itertools import product


def panel_grid():
    for panels,width,free_strain,transfer,girth in product((1,2,3),(100,150),(.12,.20,.25),(.45,.60,.75),(750,900,1100)):
        change=panels*width*free_strain*transfer
        yield dict(number_of_equivalent_cooperating_panels=panels,assumed_panel_length_mm=width,unloaded_material_strain=free_strain,
                   illustrative_loaded_conversion=transfer,named_dimension_mm=girth,net_change_mm=round(change,4),
                   equivalent_dimension_change=round(change/girth,7))


def duty_runtime():
    for battery,usable,draw,standby in product((12,24,37),(.70,.80,.90),(2,4,6,9),(.0,.5)):
        yield dict(total_wh=battery,usable_fraction=usable,mean_active_w=draw,control_aux_w=standby,
                   maximum_illustrative_powered_hours=round(battery*usable/(draw+standby),5))


def workshop():
    for installed,hours,process,yield_first,labor,parts,handled in product(
            (58000,125000),(12,16),(.45,.8,1.2),(.78,.90,.96),(28,49),(31,62),(5,16)):
        theoretical=295*hours/process
        accepted=theoretical*yield_first
        added=(parts+labor*handled/60)/yield_first
        yield dict(installed_workshop_cell=installed,productive_days=295,hours_per_day=hours,optimized_hours_per_attempt=process,
                   first_pass=yield_first,accepted_utilization_ceiling=round(accepted,3),labor_rate=labor,staff_minutes_per_attempt=handled,
                   goods_cost_per_attempt=parts,annual_capital_allocated_per_paid_first_fit=round(installed*.18/accepted,6),
                   direct_material_staff_and_capital_per_paid=round(added+installed*.18/accepted,6))
