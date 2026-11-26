"""Independent replay for driving responsibility, national travel and first novice starts."""

from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction

START, END = date(2036, 1, 1), date(2036, 12, 31)
US = frozenset(
    "AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS "
    "MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split()
)
INTENT = {"definitely_yes", "probably_yes", "probably_no", "definitely_no", "unsure", "already_learned", "missing"}


@dataclass(frozen=True)
class Segment:
    state: str
    vehicle_miles: float
    onboard_driving_or_standby: bool
    sustained_tactical_remote_driving: bool
    independently_verified_ordinary_ads_authority: bool
    automated_control_level: str
    human_steering_installed: bool
    human_brake_installed: bool
    human_accelerator_installed: bool
    independent_census_urban_area: str = ""


@dataclass(frozen=True)
class Journey:
    original_road_leg: str
    day: date
    light_duty: bool
    traveling_people_including_solo_personal_driver: int
    weight: float
    segments: tuple[Segment, ...]


@dataclass(frozen=True)
class Novice:
    identity: str
    domestic_at_start: bool
    age_at_start_of_2036: int
    prior_license: bool
    prior_permit: bool
    prior_organized_instruction: bool
    independent_cohort_weight: float
    first_permit_or_first_organized_instruction_in_2036: bool | None
    survey_expectation_next_24_months: str


def ratio(n, d):
    return round(float(n/d), 9) if d else 0


def unique(values):
    ids = tuple(values)
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate original identity")


def credits(s):
    return (
        s.automated_control_level in {"L4", "L5"} and s.independently_verified_ordinary_ads_authority
        and not s.onboard_driving_or_standby and not s.sustained_tactical_remote_driving
    )


def travel(journeys, audited_coverage):
    unique(r.original_road_leg for r in journeys)
    amounts = dict.fromkeys(("all_vehicle_miles", "occupied_miles", "empty_light_duty_miles", "light_duty_person_trips",
                             "fully_driverless_person_trips", "driverless_occupied_miles", "controls_free_driverless_miles",
                             "sustained_tactical_remote_occupied_miles", "level_2_3_occupied_miles",
                             "occupied_miles_with_human_responsibility", "human_responsibility_with_l2_l3_assistance_miles"), Fraction(0))
    urban = {}
    for j in journeys:
        if not START <= j.day <= END or j.traveling_people_including_solo_personal_driver < 0 or not j.segments:
            continue
        if j.weight <= 0 or any(s.vehicle_miles <= 0 for s in j.segments):
            raise ValueError("Positive original distances and survey weights required")
        domestic = [s for s in j.segments if s.state in US]
        weight = Fraction(str(j.weight))
        occupied = j.traveling_people_including_solo_personal_driver
        if occupied and j.light_duty and len(domestic) == len(j.segments):
            people = occupied * weight
            amounts["light_duty_person_trips"] += people
            if all(map(credits, domestic)):
                amounts["fully_driverless_person_trips"] += people
        for s in domestic:
            miles = weight * Fraction(str(s.vehicle_miles))
            amounts["all_vehicle_miles"] += miles
            if not j.light_duty:
                continue
            if not occupied:
                amounts["empty_light_duty_miles"] += miles
                continue
            amounts["occupied_miles"] += miles
            if s.onboard_driving_or_standby or s.sustained_tactical_remote_driving:
                amounts["occupied_miles_with_human_responsibility"] += miles
            qualified = credits(s)
            if s.independent_census_urban_area:
                known, credited_urban = urban.get(s.independent_census_urban_area, (Fraction(0), Fraction(0)))
                urban[s.independent_census_urban_area] = known+miles, credited_urban+(miles if qualified else 0)
            if s.sustained_tactical_remote_driving:
                amounts["sustained_tactical_remote_occupied_miles"] += miles
            if s.automated_control_level in {"L2", "L3"}:
                amounts["level_2_3_occupied_miles"] += miles
                if s.onboard_driving_or_standby or s.sustained_tactical_remote_driving:
                    amounts["human_responsibility_with_l2_l3_assistance_miles"] += miles
            if qualified:
                amounts["driverless_occupied_miles"] += miles
                if not (s.human_steering_installed or s.human_brake_installed or s.human_accelerator_installed):
                    amounts["controls_free_driverless_miles"] += miles
    occupied = amounts["occupied_miles"]
    credited = amounts["driverless_occupied_miles"]
    controls = amounts["controls_free_driverless_miles"]
    person = amounts["light_duty_person_trips"]
    driverless_person = amounts["fully_driverless_person_trips"]
    national = audited_coverage >= US
    majority = national and credited*2>occupied
    urban_gate = sum(10*credited_area >= total_area for total_area, credited_area in urban.values()) >= 2
    return {
        **{k: float(v) for k, v in amounts.items()}, "nationally_audited": national,
        "driverless_occupied_mile_fraction": ratio(credited,occupied),
        "fully_driverless_person_trip_fraction": ratio(driverless_person,person),
        "driverless_mile_majority": majority,
        "driverless_70_percent_miles": national and bool(occupied) and 10*credited>=7*occupied,
        "driverless_person_trip_majority": national and 2*driverless_person>person,
        "regional_mixed_below_national_majority": national and bool(occupied) and not majority
        and (10*credited>=occupied or urban_gate),
        "human_responsibility_majority_with_assistance_quarter": national and bool(occupied)
        and 2*amounts["occupied_miles_with_human_responsibility"] > occupied
        and 4*amounts["human_responsibility_with_l2_l3_assistance_miles"] >= occupied,
        "majority_at_least_80_percent_of_credited_miles_controls_free": majority and 5*controls>=4*credited,
    }


def training(records, independent_intent_sample_verified, national_cohort_verified):
    unique(r.identity for r in records)
    total = known = start = Fraction(0)
    categories = dict.fromkeys(INTENT,Fraction(0))
    for r in records:
        if not (r.domestic_at_start and 16<=r.age_at_start_of_2036<=24
                and not (r.prior_license or r.prior_permit or r.prior_organized_instruction)):
            continue
        if r.independent_cohort_weight <= 0 or r.survey_expectation_next_24_months not in INTENT:
            raise ValueError("Need a positive cohort weight and auditable response category")
        w = Fraction(str(r.independent_cohort_weight))
        total += w
        if r.first_permit_or_first_organized_instruction_in_2036 is not None:
            known += w
            if r.first_permit_or_first_organized_instruction_in_2036:
                start += w
        categories[r.survey_expectation_next_24_months] += w
    yes = categories["definitely_yes"]+categories["probably_yes"]
    missing_start = total-known
    missing_survey = categories["missing"]
    data_ok = national_cohort_verified and independent_intent_sample_verified and total>0
    conservative = data_ok and 10*(start+missing_start)<total and 5*(yes+missing_survey)<total
    return {
        "original_risk_set_weight":float(total),"first_start_fraction_confirmed":ratio(start,total),
        "first_start_fraction_upper_with_unknown":ratio(start+missing_start,total),
        "intent_yes_fraction_confirmed":ratio(yes,total),"intent_yes_fraction_upper_with_unknown":ratio(yes+missing_survey,total),
        "intent_unsure_weight":float(categories["unsure"]),"intent_already_learned_weight":float(categories["already_learned"]),
        "intent_missing_weight":float(missing_survey),"starts_missing_weight":float(missing_start),
        "rare_training_verified_conservatively":conservative,
        "rare_training_with_stricter_5_percent_starts":conservative and 20*(start+missing_start)<total,
    }


def examples():
    manual = Segment("TX",10,True,False,False,"L2",True,True,True)
    self_driving = Segment("TX",10,False,False,True,"L4",False,False,False)
    partial = (replace(self_driving,vehicle_miles=29),replace(manual,vehicle_miles=1))
    journeys = (
        Journey("whole-driverless",START,True,1,1,(self_driving,)),
        Journey("partial",START,True,1,1,partial),
        Journey("solo-driver",START,True,1,1,(manual,)),
        Journey("empty-reposition",START,True,0,1,(replace(self_driving,vehicle_miles=60),)),
    )
    cohort = tuple(
        Novice(f"y-{i}",True,16+i%9,False,False,False,1,i<9,"probably_yes" if i<19 else "definitely_no")
        for i in range(100)
    )
    def check(t=journeys, riders=cohort, states=US):
        road=travel(t,states)
        new=training(riders,True,True)
        return {**road, **new, "joint":road["driverless_mile_majority"] and new["rare_training_verified_conservatively"]}
    return {
        "miles_pass_but_person_trips_do_not":check(),
        "missing_one_explicit_jurisdiction_blocks_national":check(states=US-{"DC"}),
        "empty_miles_never_credit_occupied":check((*journeys[:-1],replace(journeys[-1],segments=(self_driving,)))),
        "remote_tactical_driving_excluded":check((journeys[0],replace(
            journeys[1],segments=(replace(partial[0],sustained_tactical_remote_driving=True),partial[1])),*journeys[2:])),
        "one_installed_pedal_disqualifies_controls_free":check(tuple(replace(
            j,segments=tuple(replace(s,human_brake_installed=True) for s in j.segments)) for j in journeys)),
        "exactly_10_percent_starts":check(riders=(*cohort[:9],replace(
            cohort[9],first_permit_or_first_organized_instruction_in_2036=True),*cohort[10:])),
        "exactly_20_percent_intent":check(riders=(*cohort[:19],replace(
            cohort[19],survey_expectation_next_24_months="definitely_yes"),*cohort[20:])),
        "missing_intent_can_move_over_bound":check(riders=(*cohort[:19],replace(
            cohort[19],survey_expectation_next_24_months="missing"),*cohort[20:])),
        "at_least_70_passes_on_exact_boundary":check((
            replace(journeys[0],segments=(replace(self_driving,vehicle_miles=70),)),
            replace(journeys[2],segments=(replace(manual,vehicle_miles=30),)),
        )),
        "person_trips_pass_when_mileage_does_not":check((
            replace(journeys[0],traveling_people_including_solo_personal_driver=3),
            replace(journeys[2],segments=(replace(manual,vehicle_miles=40),)),
        )),
        "earlier_learners_stay_excluded":check(riders=cohort+(
            Novice("earlier-learner",True,17,False,False,True,10,True,"definitely_yes"),)),
    }
