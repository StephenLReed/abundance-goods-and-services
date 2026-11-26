"""E-112 structural loads and original scheduled-departure sensitivities."""
from itertools import product
from math import comb, exp, lgamma, log, radians, sqrt, tan


def pressure_kpa(altitude_ft):
    meters=altitude_ft*.3048
    base=min(11000,meters)
    pressure=101.325*(1-2.25577e-5*base)**5.25588
    return pressure*exp(-9.80665*(meters-base)/(287.05287*216.65))


def loads():
    for cabin,outside,area in (
        (cab,alt,area) for cab,alt in ((8000,35000),(8000,45000),(6000,45000),(4000,51000))
        for area in (.25,1,1.4)
    ):
        delta=pressure_kpa(cabin)-pressure_kpa(outside)
        yield {
            "cabin_altitude_ft":cabin,"aircraft_altitude_ft":outside,"planar_clear_area_m2":area,
            "isa_differential_kpa":round(delta,4),"uniform_planar_resultant_kn":round(delta*area,4)
        }


def sightlines():
    for distance,support_loss in product((1,1.5,2),(0,.12,.26)):
        required=2*distance*tan(radians(30))
        yield {
            "approved_eye_to_flat_aperture_m":distance,"required_clear_span_for_60_deg_m":round(required,4),
            "illustrative_opaque_loss_as_fraction_gross":support_loss,
            "minimum_gross_width_if_horizontal_only_and_properly_positioned_m":round(required/(1-support_loss),4),
            "minimum_aggregate_gross_area_for_1m2_clear_at_same_loss":round(1/(1-support_loss),4)
        }


def ground_timing():
    for name,passenger,plane,administration,close,taxi,wait in (
        ("dedicated_ready_ramp",3,4,2,2,6,0),("busy_airport_ready",5,6,3,3,10,0),
        ("busy_airport_with_release_wait",5,6,3,3,10,14),("on_demand_servicing",5,28,8,4,9,7)
    ):
        yield {
            "case":name,"parallel_passenger_min":passenger,"parallel_equipment_readiness_min":plane,
            "parallel_lawful_processing_min":administration,"cabin_closure_min":close,"taxi_min":taxi,
            "additional_release_delay_after_other_work_min":wait,
            "door_to_wheels_off_min":max(passenger,plane,administration)+close+taxi+wait
        }


def binomial(m,p,correlation):
    if not correlation:
        return [comb(m,j)*p**j*(1-p)**(m-j) for j in range(m+1)]
    strength=1/correlation-1
    a,b=p*strength,(1-p)*strength

    def beta(x,y):
        return lgamma(x)+lgamma(y)-lgamma(x+y)

    return [exp(log(comb(m,j))+beta(j+a,m-j+b)-beta(a,b)) for j in range(m+1)]


def original_cohort_sensitivity():
    assigned=(19,16,15)
    for label,present,readiness,result,dependence in (
        ("ordinary_base",.92,(.76,.66,.81),(.94,.89,.96),.12),
        ("prepared_central",.96,(.92,.87,.94),(.96,.91,.96),.08),
        ("series_high_coordinated",.98,(.97,.95,.98),(.98,.96,.97),.04),
        ("stress_shared_release_and_weather",.93,(.87,.69,.80),(.94,.82,.89),.18)
    ):
        lifetime=[present*a*b for a,b in zip(readiness,result,strict=True)]
        bounds=[]
        for corr in (0,dependence):
            factors=[binomial(count,p,corr) for count,p in zip(assigned,lifetime,strict=True)]
            bounds.append(sum(factors[0][i]*factors[1][j]*factors[2][k]
                              for i,j,k in product(*(range(n+1) for n in assigned)) if i+j+k>=40))
        yield {
            "case":label,"assigned_original_bookings":sum(assigned),
            "arrival_and_booking_stays_active_probability":present,"expected_qualifying_original":round(sum(n*p for n,p in zip(assigned,lifetime,strict=True)),3),
            "within_airport_correlation_assumption":dependence,"probability_40_or_more_independent":round(bounds[0],6),
            "probability_40_or_more_with_site_clustering":round(bounds[1],6)
        }


def confidence():
    for success in (39,40,45,47):
        n=50
        p=success/n
        z=1.96
        denominator=1+z*z/n
        center=(p+z*z/(2*n))/denominator
        width=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/denominator
        yield {
            "original_bookings":n,"on_time":success,"observed_pass_80_percent":p>=.8,
            "illustrative_wilson_lower_independent":round(center-width,6),
            "illustrative_wilson_upper_independent":round(center+width,6)
        }


def operator_unit_economics():
    for case,bookings,timely,success_fee,variable,crew,downtime in (
        ("thin_airport_route",1120,.72,315,69,51000,19000),
        ("prepared_midsize_fbo",1730,.81,315,69,51000,25000),
        ("high_volume_ordinary_service",2450,.88,300,54,70000,29000),
        ("weather_and_released_slot_stress",1730,.65,315,78,63000,41000)
    ):
        annually_successful=round(bookings*timely)
        setup=385000
        annuity=.12/(1-(1.12)**-10)
        fixed=162000+crew+downtime+setup*annuity
        cost=fixed+variable*bookings
        net=annually_successful*success_fee-cost
        yield {
            "case":case,"annual_eligible_bookings":bookings,"paid_on_verified_success_bookings":annually_successful,
            "paid_success_premium_per_flight":success_fee,"incremental_operating_cost_all_bookings":round(cost),
            "break_even_charge_per_success":round(cost/annually_successful,2),"incremental_cash_after_capital_annualization":round(net)
        }
