"""Queue capacity, independent verification and single-sale fixture cash."""
from math import comb


def staffing():
    for staff in (1,2,3,5):
        for rate in (3,4,6):
            for window in (15,30,60):
                completed=min(30,staff*(window//rate))
                yield dict(eligible_arrivals=30,qualified_specialists=staff,minutes_per_turn=rate,elapsed=window,
                           completed=completed,deferred_not_yet_served=30-completed)


def assurance():
    for p in (.85,.90,.95,.98,.995):
        one=sum(comb(10,k)*p**k*(1-p)**(10-k) for k in (9,10))
        yield dict(per_original_request=p,pass_one_cell_independent=round(one,6),
                   pass_four_cells_independent=round(one**4,6))


def permanent_sales(inputs):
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
            yield dict(case=p["case"],calendar_year=2027+i,year_zero_investment=round(initial),
                       new_us_installs=us,new_foreign_installs=international,revenue=round(revenue),direct_cost=round(direct),
                       fixed_cash=round(fixed),closing_working_capital=round(wc),net_cash=round(cash),
                       cumulative=round(running),peak_cash=round(peak),npv=round(present))


def verification_funding():
    stages=(.35,.48,.60,.78,.97,1.16,1.48,1.83,2.65,1.25)
    for name,funded,released,mult in (("central",.60,None,1),("high",.78,2035,1),
                                     ("queue_delay",.60,2037,1),("high_overrun",.78,2035,1.30)):
        gap=0
        for year,estimated in enumerate(stages,2028):
            queue=released is not None and year>=released
            cost=estimated*(mult if queue else (.70 if year>=2035 else 1))
            gap+=cost*(1-funded)/1.12**(year-2027)
            yield dict(case=name,year=year,genuine_queue_proof_ready=queue,cost=round(cost*1e6),
                       assumed_partner_support=round(cost*funded*1e6),present_gap=round(gap*1e6))
