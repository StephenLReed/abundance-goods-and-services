"""Capacity arithmetic and independent public oversight funding."""

from math import ceil, comb, exp, factorial


def staffing():
    for calls in (3,6,8):
        duration_hours=.25
        offered=calls*duration_hours
        for seats in (2,3,4):
            occupancy=offered/seats
            if occupancy>=1:
                yield dict(arrivals_per_hour=calls,mean_handling_minutes=15,seats=seats,occupancy=round(occupancy,4),
                           probability_wait_over_two_minutes="",stable=False,paid_fte_24h=round(seats*168/40/.85,2))
                continue
            tail=offered**seats/(factorial(seats)*(1-occupancy))
            probability_delay=tail/(sum(offered**k/factorial(k) for k in range(seats))+tail)
            yield dict(arrivals_per_hour=calls,mean_handling_minutes=15,seats=seats,occupancy=round(occupancy,4),
                       probability_wait_over_two_minutes=round(probability_delay*exp(-(seats/duration_hours-calls)*2/60),4),
                       stable=True,paid_fte_24h=round(seats*168/40/.85,2))


def eligible_calls():
    for name, enroll, compatible, available, authorize, accepted in (
            ("base",.24,.43,.67,.75,.79),("central",.40,.55,.75,.80,.86),("depicted_high",.66,.77,.85,.91,.94)):
        usable=enroll*compatible*available*authorize
        yield dict(case=name,opted_in=enroll,compatible_given_enrolled=compatible,available_given_compatible=available,
                   authorized_given_available=authorize,accepted_given_authority=accepted,usable_fraction=round(usable,4),
                   accepted_fraction=round(usable*accepted,4),eligible_calls_for_mean30=ceil(30/(usable*accepted)))



def repeat_evidence():
    for n in (180,265,340,450):
        for p in (.07,.11352,.17):
            chance=1-sum(comb(n,k)*p**k*(1-p)**(n-k) for k in range(30))
            yield dict(eligible_calls=n,success_probability=p,expected_contributions=round(n*p,2),
                       probability_one_jurisdiction_over_29=round(chance,5),
                       two_independent_jurisdictions_over_29=round(chance**2,5))

def oversight_funding():
    expenses=(.25,.37,.49,.74,1.02,1.28,1.67,2.10,3.40,1.45)
    for case,support,activation,overspend in (("base",.55,None,1),("central",.69,None,1),
                                           ("high",.82,2035,1),("late",.69,2037,1),("high_overrun",.82,2035,1.4)):
        present=0
        for year,amount in enumerate(expenses,2028):
            released=activation is not None and year>=activation
            spend=amount*(overspend if released else (.57 if year>=2035 else 1))
            present+=spend*(1-support)/1.12**(year-2027)
            yield dict(case=case,calendar_year=year,full_scope_authorized_proof=released,program_cost=round(spend*1e6),
                       assumed_public_and_research_share=round(spend*support*1e6),discounted_gap=round(present*1e6))
