"""Replay the dated clinical, clothing, and whole-face participation gates."""

from calendar import monthrange
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, datetime


CUTOFF = date(2036,12,31)
START_CUTOFF = date(2035,12,31)
TRIAL_CUTOFF = date(2036,9,30)
EVIDENCE_CUTOFF = date(2038,9,30)
SAMPLED_WEEKS = set(range(1,13))


@dataclass(frozen=True)
class Treatment:
    start: date = date(2035,12,31)
    monitored_through: date = CUTOFF
    ordinary_at_start: bool = True
    matched_regimen: bool = True
    within_indication: bool = True
    complete_required_monitoring: bool = True
    effect_clinical_date: date = TRIAL_CUTOFF
    independently_published: date = EVIDENCE_CUTOFF


@dataclass(frozen=True)
class Garment:
    item_id: str
    delivered: date
    wears: tuple
    kind: str


@dataclass(frozen=True)
class Makeup:
    week: int
    scope: str
    active_seconds: float
    chosen: bool = True
    identified_device: bool = True
    independently_qualified: bool = True
    after_touchup: bool = False


def clinical_gate(course):
    if course is None:
        return False
    year = course.start.year+1
    day = min(course.start.day,monthrange(year,course.start.month)[1])
    anniversary = date(year,course.start.month,day)
    return (course.start <= START_CUTOFF and anniversary <= CUTOFF
            and course.monitored_through >= max(anniversary,date(2036,1,1))
            and course.ordinary_at_start and course.matched_regimen and course.within_indication
            and course.complete_required_monitoring and course.effect_clinical_date <= TRIAL_CUTOFF
            and course.independently_published <= EVIDENCE_CUTOFF)


def garment_gates(items):
    articles = {}
    for item in items:
        if item.item_id in articles and articles[item.item_id] != item:
            raise ValueError(f"Conflicting delivery or wear evidence for {item.item_id}")
        articles[item.item_id] = item
    n = Counter()
    for item in articles.values():
        matched = item.kind in {"made_to_measure","physically_altered","measured_stock"}
        occasions = {w for w in item.wears if item.delivered <= w.date() <= CUTOFF}
        if item.delivered.year == 2036 and len(occasions) >= 2 and matched:
            n["measured"] += 1
            n["tailored"] += item.kind != "measured_stock"
    return n["tailored"] >= 2,n["measured"] >= 2


def makeup_gates(items):
    manual,rapid,relaxed = set(),set(),set()
    for item in items:
        if not item.chosen or item.week not in SAMPLED_WEEKS:
            continue
        if item.scope in {"whole_face","chosen_manual_or_styling","single_region"}:
            manual.add(item.week)
        if (item.scope=="whole_face" and item.identified_device and item.independently_qualified
                and not item.after_touchup and 0 < item.active_seconds <= 60):
            relaxed.add(item.week)
            if item.active_seconds <= 5:
                rapid.add(item.week)
    return len(rapid)>=9,len(relaxed)>=9,len(manual)>=9


def individual_scores(advanced, broader):
    strict = "c" in advanced and len(advanced) >= 3 and bool(advanced & {"m","t"})
    return {
        "strict":strict, "all_four":len(advanced)==4, "flexible":len(advanced)>=3,
        "broader":len(broader)>=2, "nonclinical_pair":len(broader & {"e","t","m"})>=2,
    }


def person_checks():
    delivery = date(2036,1,17)
    worn = (datetime(2036,2,18,8),datetime(2036,3,5,14))
    garments = [Garment("garment-A",delivery,worn,"made_to_measure"),
                Garment("garment-B",delivery,worn,"physically_altered")]
    stock = [replace(g,kind="measured_stock") for g in garments]
    quality = [Makeup(week,"whole_face",4.8) for week in range(1,10)]
    plain = [replace(m,scope="chosen_manual_or_styling") for m in quality]
    older_dates = [replace(g,delivered=date(2035,12,31)) for g in garments]
    same_day = [replace(g,wears=(worn[0],worn[0])) for g in garments]
    good = Treatment()
    schedule = {i:3 for i in range(1,10)}
    no_schedule = {i:2 for i in range(1,10)}
    default = (good,garments,quality,schedule,False)
    variants = {
        "qualified_full":default,
        "nonclinical_three":(None,*default[1:]),
        "lawful_early_confirmation_later":(replace(good,start=date(2035,6,1)),*default[1:]),
        "late_ordinary_launch":(replace(good,start=date(2036,3,1)),*default[1:]),
        "efficacy_trial_only":(replace(good,ordinary_at_start=False),*default[1:]),
        "regimen_mismatch":(replace(good,matched_regimen=False),*default[1:]),
        "outside_indication":(replace(good,within_indication=False),*default[1:]),
        "missing_monitoring":(replace(good,complete_required_monitoring=False),*default[1:]),
        "one_day_before_anniversary":(replace(good,monitored_through=date(2036,12,30)),*default[1:]),
        "clinical_endpoint_after_cutoff":(replace(good,effect_clinical_date=date(2036,10,1)),*default[1:]),
        "publication_after_close":(replace(good,independently_published=date(2038,10,1)),*default[1:]),
        "stock_pair_and_manual_makeup":(good,stock,plain,schedule,False),
        "duplicate_article":(good,garments[:1]*2,plain,schedule,False),
        "two_receipts_same_wear_occasion":(good,same_day,plain,schedule,False),
        "prior_year_delivery":(good,older_dates,plain,schedule,False),
        "different_weeks_required":(good,stock,quality[:8]+quality[:1],schedule,False),
        "single_face_region_only":(good,stock,[replace(m,scope="single_region") for m in quality],schedule,False),
        "eight_with_nine_attempts_after_touchup":(good,stock,quality[:8]+[replace(quality[-1],after_touchup=True)],schedule,False),
        "sixty_second_sensitivity":(good,stock,[replace(m,active_seconds=58) for m in quality],schedule,False),
        "tailoring_makeup_therapy_without_exercise":(good,garments,quality,no_schedule,False),
        "clinician_governed_conventional_care":(None,stock,plain,{},True),
    }
    for name,(course,clothes,looks,sessions,ordinary_appearance_care) in variants.items():
        clinical = clinical_gate(course)
        tailor,fit = garment_gates(clothes)
        rapid,relaxed,style = makeup_gates(looks)
        exercise = sum(sessions.get(i,0)>=3 for i in SAMPLED_WEEKS)>=9
        advanced = {k for k,v in zip("etmc",(exercise,tailor,rapid,clinical)) if v}
        broader = {k for k,v in zip("etmc",(exercise,fit,style,ordinary_appearance_care)) if v}
        relaxed_flags = advanced | ({"m"} if relaxed else set())
        yield {"case":name,"course_12_months_e079":clinical,"exercise_schedule":exercise,
               "two_qualifying_tailored":tailor,"two_measured_fitted":fit,"rapid_whole_face":rapid,
               "sixty_second_whole_face":relaxed,"chosen_weekly_styling":style,
               **individual_scores(advanced,broader),"strict_relaxed_time":individual_scores(relaxed_flags,broader)["strict"]}
