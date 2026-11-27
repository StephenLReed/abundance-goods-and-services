"""Screen original service acceptance and economic allocation of staffed support."""

from itertools import product
from math import prod


def cost():
    for capital,annual_keep,use,staff_rate,staff_minutes in product(
            (9000,15000,31000,125000),(450,900,10000),(60,120,240,480),(28,52,85),(21,42,43)):
        equipment=(.18*capital+annual_keep)/use
        labor=staff_minutes*staff_rate/60
        yield dict(installed_capital=capital,annual_service=annual_keep,paid_original_accepted_sessions=use,
                   equipment_per_accepted_session=round(equipment,4),allocated_assistance_minutes=staff_minutes,
                   staff_per_accepted_session=round(labor,4),total_direct_per_accepted=round(equipment+labor,4))


def assurance():
    for consent,fit,approved,observed,risk in product((.95,.98,.995),(.88,.96,.985),(.91,.96,.99),(.95,.98,.995),(40,500,3000)):
        yield dict(original_consent=consent,matched_permitted_configuration=fit,controlled_validated_contact=approved,
                   independent_final_event=observed,toy_joint_first_acceptance=round(prod((consent,fit,approved,observed)),7),
                   zero_event_ideal_independent_exposures=risk,zero_severe_one_sided95=round(1-.05**(1/risk),7))
