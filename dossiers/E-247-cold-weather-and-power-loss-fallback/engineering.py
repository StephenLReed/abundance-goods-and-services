"""Resource bounds and a separately funded two-territory operating program."""
from math import ceil


def reserve():
    for accessible in (.50,.65,.80,.94):
        for demand in (.18,.37,.75,1.37):
            for hours in (24,72):
                usable=13.5*accessible*.9
                yield dict(nameplate_kwh=13.5,accessible_fraction=accessible,delivery_efficiency=.9,mean_kw=demand,
                           hours_requested=hours,continuous_hours_without_recharge=round(usable/demand,3),
                           no_recharge_nameplate_needed=round(demand*hours/(accessible*.9),3),
                           delivered_mwh_10000_addresses=round(demand*hours*10,3))


def unit_cost():
    for scope,capex,annual,materials in (("mechanical_and_local",525,62,150),
                                        ("local_automation_and_reused_storage",1360,118,240),
                                        ("new_storage_plus_basic_bundle",9350,240,1720),
                                        ("expanded_heat_combinations",18400,480,4300)):
        for service_years in (8,12,15):
            yield dict(scope=scope,initial_installed_cost=capex,annual_readiness_opex=annual,
                       illustrative_capacity_replacement_reserve_within_initial=materials,service_years=service_years,
                       annual_equivalent_at_5pct=round(capex*.05/(1-1.05**(-service_years))+annual,2))


def effective_sample():
    for catchments in (5,8,10):
        for n in (100,160,250):
            group=n/catchments
            for correlation in (.01,.04,.09):
                design=1+(group-1)*correlation
                yield dict(original_addresses=n,catchments=catchments,same_catchment_correlation=correlation,
                           simple_cluster_design_effect=round(design,5),effective_sample=round(n/design,3))


def program_funding():
    paths=(("base",.53,6800,8,.89,0),("central",.67,12400,12,1,.10),
           ("depicted_high",.79,17000,14,1.10,.31),("staffed_delay",.67,12400,12,1.13,.10),
           ("stress_short_funding",.46,17000,14,1.30,.31))
    stages=(.026,.061,.10,.17,.25,.38,.54,.74,1,1.09)
    for name,funding,stock,hubs,cost_factor,storage_fraction in paths:
        discounted=0
        last=0
        for year,scale in enumerate(stages,2028):
            homes=round(stock*scale)
            operating=round(hubs*scale)
            gross_installs=ceil(max(0,homes-last*.975))
            new_storage=round(gross_installs*storage_fraction)
            extended=name in ("depicted_high","stress_short_funding")
            thermal_upgrades=round(gross_installs*.35) if extended else 0
            added_hubs=max(0,operating-round(hubs*stages[year-2029] if year>2028 else 0))
            capital=(gross_installs*1350+new_storage*6500+thermal_upgrades*5200+added_hubs*180000)*cost_factor
            costs=(homes*(190 if extended else 135)+operating*(214000 if extended else 178000)+390000)*cost_factor
            total=capital+costs
            discounted+=(1-funding)*total/1.12**(year-2027)
            yield dict(case=name,year=year,contracted_original_home_stock=homes,hubs_open=operating,
                       net_additions_and_replacement=gross_installs,new_storage_additions=new_storage,thermal_improvements=thermal_upgrades,
                       installation_capital=round(capital),service_fuel_staff_opex=round(costs),
                       assumed_external_support=round(total*funding),discounted_gap=round(discounted))
            last=homes
