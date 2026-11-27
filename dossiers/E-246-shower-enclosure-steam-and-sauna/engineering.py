"""Installed project cash and separate physical indicators and proof funding."""

def hardware_sales(inputs):
    for p in inputs:
        cost_rate=p["cost_mult"]
        price=p["price"]*p["price_mult"]
        initial=p["launch"]*cost_rate
        present=running=-initial
        peak=initial
        old_wc=0
        for i,entered in enumerate(p["starts"],1):
            us=min(entered,p["us_suitable_purchase_flow"])
            international=min(round(entered*p["foreign_new_fraction"]),p["foreign_suitable_purchase_flow"]) if i>=4 else 0
            revenue=price*(us+international*p["foreign_price"])
            direct=(us+international)*p["direct_and_warranty"]*cost_rate
            fixed=p["fixed"]*cost_rate*1.025**(i-1)
            wc=.10*revenue
            cash=revenue-direct-fixed-(wc-old_wc)
            old_wc=wc
            running+=cash
            present+=cash/1.12**i
            peak=max(peak,-running)
            yield dict(offer=p["offer"],case=p["case"],calendar_year=2027+i,year_zero_investment=round(initial),
                       new_us_installs=us,new_foreign_installs=international,revenue=round(revenue),direct_cost=round(direct),
                       fixed_cash=round(fixed),closing_working_capital=round(wc),net_cash=round(cash),
                       cumulative=round(running),peak_cash=round(peak),npv=round(present))



def air_inventory():
    # Empty-air illustration. Same pair of partial pressures used for all room volumes.
    initial_density=.5*2644/(461.5*(22+273.15))
    for volume in (3,4,6):
        for end_rh in (.8,1):
            final_density=end_rh*9593/(461.5*(45+273.15))
            extra=(final_density-initial_density)*volume
            sensible=1.18*volume*1.005*23
            latent=extra*2395
            yield dict(volume_cubic_m=volume,initial_c=22,initial_rh=.5,comparison_final_c=45,
                       comparison_final_rh=end_rh,additional_air_vapor_kg=round(extra,4),
                       energy_air_and_vapor_only_kwh=round((sensible+latent)/3600,4),
                       comparison_input_6kw_15min=1.5)


def recovery_cost():
    for monthly in (4,8,16):
        for cycle in (1.5,2.4,4.0):
            yield dict(periods_per_month=monthly,metered_example_kwh_per_period=cycle,
                       annual_kwh=monthly*12*cycle,cost_at_18c_per_kwh=round(monthly*12*cycle*.18,2),
                       cost_at_30c_per_kwh=round(monthly*12*cycle*.30,2))


def independent_proof():
    for name,share,mult,full in (("central",.6,1,False),("depicted_high",.76,1,True),("moisture_rework",.76,1.33,True)):
        gap=0
        for year,plan in enumerate((.32,.52,.70,.93,1.36,1.72,2.18,2.78,4.10,2.20),2028):
            high_scope=full and year>=2035
            spend=plan*(mult if high_scope else (.69 if year>=2035 else 1))
            gap+=spend*(1-share)/1.12**(year-2027)
            yield dict(case=name,year=year,full_dual_verification_released=high_scope,proof_spend=round(spend*1e6),
                       assumed_external_support=round(spend*share*1e6),npv_gap=round(gap*1e6))
