"""Separate equipment cost, staffed time and independent trial funding."""
from math import comb


def labor():
    for total in (12,24,30,60):
        for nominal,setup in ((12,0),(12,5),(8,5)):
            for rate in (35800/2080,30,44):
                annual=12*total*(nominal-setup)/60
                yield dict(monthly_original_jobs=total,gross_aide_minutes_saved=nominal,still_needed_minutes=setup,
                           paid_rate_per_hour=round(rate,2),annual_redeployable_hours=round(annual,2),
                           annual_direct_labor_value=round(annual*rate,2))


def assurance():
    for p in (.85,.90,.95,.97):
        one=sum(comb(20,k)*p**k*(1-p)**(20-k) for k in range(18,21))
        for events in (100,1000,2995):
            yield dict(illustrative_original_success=p,pass_one_18of20=round(one,6),pass_all_five_unclustered=round(one**5,6),
                       independent_exposures_no_serious_event=events,one_sided_upper95=round(1-.05**(1/events),6))


def tipping_comparison():
    for mass,offset in ((40,.2),(65,.28),(85,.35)):
        for load in (100,200):
            yield dict(mass_example_kg=mass,cg_distance_from_tipping_edge_m=offset,
                       illustrative_static_restoring_nm=round(mass*9.81*offset,2),comparison_load_newtons=load,
                       disturbance_height_m=.9,illustrative_external_moment_nm=round(.9*load,2))


def funded_validation():
    stages=(.46,.69,.93,1.25,1.63,2.10,2.67,3.54,5.90,3.70)
    for name,share,ready,mult in (("central",.57,None,1),("depicted_high",.73,2035,1),
                                     ("support_delayed",.57,2037,1),("high_overrun",.73,2035,1.30)):
        gap=0
        for year,plan in enumerate(stages,2028):
            full=ready is not None and year>=ready
            cost=plan*(mult if full else (.62 if year>=2035 else 1))
            gap+=cost*(1-share)/1.12**(year-2027)
            yield dict(case=name,year=year,advanced_scope_independently_qualified=full,program_spend=round(cost*1e6),
                       assumed_public_partner_support=round(cost*share*1e6),discounted_gap=round(gap*1e6))
