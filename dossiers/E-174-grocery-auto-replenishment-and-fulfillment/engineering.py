"""Replay need, delivery and dedicated fixed-route financing."""

from itertools import product


def order_yield():
    for true_rate,detection,false_rate,nlines,line_success,receipt in product(
            (.10,.20,.35),(.90,.97),(.025,.10),(6,12,20),(.94,.98,.995),(.985,1)):
        actual=true_rate*detection
        unnecessary=(1-true_rate)*false_rate
        yield dict(need_rate=true_rate,sensitivity=detection,false_needed_rate=false_rate,
                   positive_predictive_fraction=round(actual/(actual+unnecessary),7),lines_per_basket=nlines,
                   first_line_success=line_success,independent_receipt=receipt,
                   complete_first_basket=round(line_success**nlines*receipt,7))


def route_density():
    for capex,homes,baskets,variable in product((170000,300000,650000),(40,100,200,320),(.5,1,2),(1.4,3.2,5.6)):
        annual=52*homes*baskets
        yield dict(investment=capex,served_homes=homes,weekly_baskets_per_home=baskets,
                   annual_cost_fraction=.12,annual_first_baskets=round(annual),
                   fixed_per_basket=round(.12*capex/annual,6),direct_variable_per_basket=variable,
                   fixed_and_variable_per_basket=round(.12*capex/annual+variable,6))


def tube_finances():
    programs=(("sparse",.52,385000,67,3.9,(1,1,0,1,1,2,2,3,3,4)),
              ("central",.80,300000,140,3.2,(1,1,1,1,2,2,3,4,5,7)),
              ("dense_conditional",1.13,260000,225,2.55,(2,2,3,4,6,8,10,14,20,27)))
    for name,frequency,capex,homes,cost,annual_new in programs:
        sites=cash=npv=peak=0
        for i,added in enumerate(annual_new,1):
            sites+=added
            baskets=round(sites*52*frequency*homes)
            homes_pay=sites*homes*18*12
            anchor=sites*31500
            build=capex*added
            op=sites*(14500+capex*.035)+cost*baskets+385000*1.025**(i-1)
            free=homes_pay+anchor-build-op
            cash+=free
            npv+=free/1.12**i
            peak=max(peak,-cash)
            yield dict(case=name,year=2028+i,sites=sites,assumed_active_tariff_homes=sites*homes,baskets=baskets,
                       household_receipts=round(homes_pay),building_anchor_receipts=round(anchor),construction=round(build),
                       operating_and_maintenance=round(op),net=round(free),peak_funding=round(peak),
                       npv_to_date=round(npv))
