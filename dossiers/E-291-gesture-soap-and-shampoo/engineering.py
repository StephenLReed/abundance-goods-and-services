"""Physical use sensitivities, funded proof and single-sale equipment economics."""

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


def nuisance():
    for negative in (8,24,48):
        for false_rate in (.001,.003,.01):
            yield dict(days=30,daily_positive=4,daily_unrelated=negative,conditional_recall=.95,
                       false_start_rate=false_rate,missed_positive=round(30*4*.05,2),
                       unwanted_dispense=round(30*negative*false_rate,2))


def sample_bounds():
    for n in (100,200,299,600,1200):
        yield dict(no_false_start_original_negative_windows=n,one_sided95_upper_bound=round(1-.05**(1/n),6),
                   count_allowed_at_1pct=n//100)


def field_funding():
    stages=(.21,.32,.44,.58,.72,.90,1.16,1.46,2.25,1.09)
    for name,funding,mult in (("central",.54,1),("depicted_high",.69,1),("slow_lab",.54,1.24)):
        gap=0
        for year,planned in enumerate(stages,2028):
            cost=planned*mult*(.72 if name=="central" and year>=2035 else 1)
            gap+=cost*(1-funding)/1.12**(year-2027)
            yield dict(case=name,year=year,independent_field_and_lab_spend=round(cost*1e6),
                       assumed_funding=round(cost*funding*1e6),discounted_gap=round(gap*1e6))
