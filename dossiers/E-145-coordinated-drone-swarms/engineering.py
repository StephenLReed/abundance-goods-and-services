"""Service capacity, observation reliability and distinct demonstration funding."""


def capacity():
    for turnaround in (18, 30, 50):
        for staffed, availability, handoff in ((True,.72,.88),(False,.80,.90)):
            quota=6*8*60/turnaround*availability*handoff
            yield dict(aircraft=6,hours=8,turnaround_minutes=turnaround,staffed=staffed,
                       conditional_aircraft_availability=availability,accepted_fraction=handoff,
                       supply_ceiling_accepted_per_day=round(quota,1),
                       supply_ceiling_accepted_300_days=round(quota*300))


def reliability():
    for common in (.04,.075,.10,.15):
        for unit in (.92,.95,.97,.99):
            joint=(1-common)*unit**2
            yield dict(common_stop=common,each_aircraft_conditional=unit,coordinated_success=round(joint,4),
                       meets_inspection_threshold=joint>=.85)


def light():
    for distance in (10,20,35):
        for sources in (1,4):
            yield dict(sources=sources,distance_m=distance,example_lamp_candela=1000,
                       ideal_lux=round(sources*1000/distance**2,2),
                       lux_if_35pct_overall_transfer=round(.35*sources*1000/distance**2,2))


def proof_budget():
    stages=(.18,.24,.35,.44,.55,.70,.89,1.18,2.70,1.05)
    for name,partner,cutover,extension in (("central",.65,None,1),("depicted_high",.82,2035,1),
                                          ("late_authority",.65,2037,1),("high_overrun",.82,2035,1.35)):
        gap=0
        for year,estimate in enumerate(stages,2028):
            released = cutover is not None and year>=cutover
            cost=estimate*(extension if released else (.44 if year>=2035 else 1))
            gap+=cost*(1-partner)/1.12**(year-2027)
            yield dict(case=name,calendar_year=year,depicted_extensions_release=released,ground_and_test_spend=round(cost*1e6),
                       assumed_host_and_partner_funding=round(cost*partner*1e6),cumulative_discounted_gap=round(gap*1e6))
