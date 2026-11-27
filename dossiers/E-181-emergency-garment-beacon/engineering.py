"""Illustrative optical reserve, nuisance exposure and positive predictive fractions."""

from itertools import product
from math import log


def reserve():
    for nominal,retained,emergency,light,electronics in product((2.5,3.7,5),(.65,.80,.95),(.45,.60,.85),(1.6,2.,4.),(.2,.25,.4)):
        energy=nominal*retained*emergency
        yield dict(nominal_wh=nominal,aged_capacity=retained,share_reserved=emergency,light_w=light,support_w=electronics,
                   usable_wh=round(energy,6),runtime_min=round(60*energy/(light+electronics),6))


def exposure():
    for hours,rate in product((20000,40000,100000,300000,600000,1200000),(1/10000,1/100000)):
        bound=-log(.05)/hours
        yield dict(illustrative_zero_event_independent_wearer_hours=hours,allowed_false_per_hour=rate,
                   zero_events_upper_one_sided95_per_hour=round(bound,12),satisfies_independent_bound=bound<=rate)


def confounding():
    for natural,sens,false in product((1e-6,1e-5,1e-4),(.9,.95),(1e-4,1e-5,1e-6)):
        tp=1e6*natural*sens
        fp=1e6*(1-natural)*false
        yield dict(hypothetical_incident_per_window=natural,sensitivity=sens,false_positive_per_nonincident=false,
                  true_per_million=round(tp,6),false_per_million=round(fp,6),
                  fraction_true_among_activations=round(tp/(tp+fp),6))
