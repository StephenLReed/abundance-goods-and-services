"""U.S. cross-sector scenario, task-family scope and approved primary probabilities."""

from math import ceil

from acceptance import SECTORS

APPROVED = (
    ("slow",3.500,27.852,60.329,24.352,11.819,.413,1.049,20.144,.062,7.36,11.54,.693,59.81,27.39,1.44),
    ("central",11.434,52.090,43.629,40.656,4.281,3.258,5.331,35.567,.203,17.33,25.18,3.787,63.47,42.32,5.33),
    ("rapid",29.223,77.889,21.128,48.666,.983,16.571,20.568,56.830,.520,37.46,46.04,15.196,69.06,57.23,14.81),
)
SCOPES = {
    "slow": ((94.91,53.69,21.76),(77.87,20.98,6.28),(84.09,20.43,5.03),(96.66,66.60,41.60),(84.66,26.96,8.93)),
    "central": ((96.69,69.95,30.52),(82.22,36.49,11.92),(87.22,36.09,9.59),(98.02,80.17,51.70),(88.26,44.12,15.59)),
    "rapid": ((98.30,84.53,39.68),(88.11,57.55,20.12),(91.53,57.63,16.23),(99.07,90.67,60.54),(92.69,65.18,24.32)),
}
# Task-family units include cabless, conventional and cab-retained assets; both roles are disjoint.
TASK = {
    "farming":("application_spraying","field_material_haulage",23000,17000),
    "construction":("ground_preparation_compaction","site_material_handling",26000,32000),
    "freight":("terminal_moves","pallet_container_public_road",14000,62000),
    "delivery":("public_address_sidewalk","local_road_small_parcel",46000,14000),
    "mining":("surface_and_underground_loading","mine_site_haulage",3400,5100),
}

# Units and separately verified OEMs, true physical sites, independent site holders, and hours per participating machine.
DEPLOY = {
    "base": ((210,1,12,3,520),(47,1,6,2,590),(75,1,7,2,1540),(1500,3,23,5,620),(70,1,6,2,1950)),
    "central": ((1250,3,42,12,810),(285,2,8,5,850),(230,2,9,4,1720),(6800,4,115,32,850),(190,1,12,4,2570)),
    "central_if_second_mining_oem": ((1250,3,42,12,810),(285,2,8,5,850),(230,2,9,4,1720),(6800,4,115,32,850),(220,2,13,5,2570)),
    "series_high": ((25200,6,2200,680,1100),(33060,7,850,285,1280),(44080,8,480,155,2610),
                    (49800,8,1400,345,1480),(5610,5,280,94,3940)),
}
HIGH_ROLES = ((15000,10200),(13500,19560),(12500,31580),(42100,7700),(2090,3520))
ROLE_SHARES_FOR_TARGET = (("base",(.63,.56,.93,.98,.22)),("central",(.63,.58,.87,.91,.27)),
                          ("central_if_second_mining_oem",(.63,.58,.87,.91,.27)))


def forecast():
    fields = ("track all_five at_least_three one_or_two three_or_four zero unconditional_marginal_product lower_casewise_bound "
              "upper_casewise_bound all_five_share_ten_pct public_road_freight heavy_construction "
              "all_five_public_road_and_heavy cab_retained_or_retrofitted_widespread all_five_given_ai_by_2030 all_five_without_early_ai").split()
    yield from (dict(zip(fields,row,strict=True)) for row in APPROVED)


def sector_forecast():
    for track,items in SCOPES.items():
        for sector,(single,routine,diffusion) in zip(SECTORS,items,strict=True):
            yield {"track":track,"sector":sector,"one_program":single,"routine":routine,"at_least_ten_percent_matched":diffusion}


def market():
    fractions=dict(ROLE_SHARES_FOR_TARGET)
    for case,items in DEPLOY.items():
        for idx,(sector, (units,oems,sites,holders,hours)) in enumerate(zip(SECTORS,items,strict=True)):
            first,second,n1,n2=TASK[sector]
            if case=="series_high":
                p1,p2=HIGH_ROLES[idx]
            else:
                p1=round(units*fractions[case][idx])
                p2=units-p1
            assert p1+p2==units and p1<=n1 and p2<=n2
            routine = units>=100 and oems>=2 and sites>=10 and holders>=2 and hours>=250
            yield {
                "case":case,"sector":sector,"task_one":first,"task_two":second,"assumed_matched_all_new_units_role_one":n1,
                "assumed_matched_all_new_units_role_two":n2,"projected_cabless_units_role_one":p1,"projected_cabless_units_role_two":p2,
                "projected_cabless_units":units,"expected_independent_releasing_oems":oems,"expected_qualified_customer_sites":sites,
                "expected_independent_customer_groups":holders,"reference_annual_verified_hours_for_one_anchor_machine_per_site":hours,
                "scope_requires_three_independent_work_months":True,"qualified_cabless_share_of_new_same_role_equipment":round(units/(n1+n2),6),
                "routine_if_external_traces_validate":routine,"at_least_ten_percent_even_after_scope_matching":routine and units*10>=n1+n2,
            }


def high_ramp():
    cases=[r for r in market() if r["case"]=="series_high"]
    for year,parts,spares in (
        (2029,(.018,.003,.003,.07,.005),.095),(2030,(.035,.009,.015,.12,.014),.088),
        (2031,(.08,.024,.038,.21,.039),.08),(2032,(.17,.074,.11,.34,.085),.074),
        (2033,(.32,.18,.26,.48,.19),.067),(2034,(.54,.39,.50,.64,.42),.067),
        (2035,(.79,.69,.78,.83,.71),.062),(2036,(1,1,1,1,1),.06),
    ):
        for goal,scale in zip(cases,parts,strict=True):
            units=round(goal["projected_cabless_units"]*scale)
            gross=ceil(units/(1-spares))
            yield {
                "sector":goal["sector"],"year":year,"qualified_cabless_new_deliveries":units,"gross_starts_at_assumed_qualification_yield":gross,
                "annual_qualified_oem_plant_sites_needed_if_5000_gross_each":ceil(gross/5000),
                "min_eligible_customer_sites_at_ramp":round(goal["expected_qualified_customer_sites"]*scale**.82),
            }
