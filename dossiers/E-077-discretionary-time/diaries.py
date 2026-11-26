"""Reconcile original primary activities, overlapping leisure and selected tests, and linked evidence."""

from dataclasses import dataclass
from random import Random


BROAD = ("social","active_sport","interest_reading","craft","other_leisure","tv","games","leisure_computer","leisure_travel")
PASSIVE_AND_TRAVEL = ("tv","games","leisure_computer","leisure_travel")
SELECTED_LOWER = ("social","active_sport","interest_reading","craft","personal_learning","direct_care")
SELECTED_BROAD = ("social","active_sport","interest_reading","craft")
PASSIVE = ("tv","games","leisure_computer")


@dataclass
class DiaryPerson:
    age: str
    employed: bool
    income_band: str
    parent: bool
    caregiver: bool
    work_access: float
    home_access: float
    interest_access: float
    desire_rank: float
    income_rank: float
    evidence_rank: float
    income_noise: float
    before: dict


@dataclass(frozen=True)
class Release:
    work_access: bool
    home_access: bool
    interest_access: bool
    work_minutes: float
    gross_home_minutes: float
    oversight_minutes: float
    net_home_minutes: float
    broad_gain: float
    linked: bool
    wanted_control: bool
    cash_preserved: bool
    reclassified_broad_minutes: float


def inherited(spec):
    result = {}
    for key, details in spec.items():
        result[key] = {**result.get(details.get("inherit"),{}),**details}
    return result


def sum_keys(record, keys):
    return sum(record[k] for k in keys)


def weights(people, age_weights):
    counts = {age:sum(p.age==age for p in people) for age in age_weights}
    return tuple(age_weights[p.age]/counts[p.age] for p in people)


def base_population(config):
    rng = Random(775129)
    people = []
    for _ in range(config["fixture_adults"]):
        age = "25_to_54" if rng.random()<.75 else "55_to_64"
        employed = rng.random()<(.821 if age=="25_to_54" else .631)
        parent = rng.random()<(.51 if age=="25_to_54" else .19)
        caregiver = rng.random()<.29
        income = rng.choices(("lower","middle","upper"),(.26,.50,.24))[0]
        initial = {
            "working": rng.uniform(278,368) if employed else 0,
            "commuting": rng.uniform(12,40) if employed else 0,
            "household": rng.uniform(70,161)+8*parent,
            "care_admin": rng.uniform(1,23) if caregiver else rng.uniform(0,8),
            "direct_care": rng.uniform(15,70) if parent or caregiver else rng.uniform(0,11),
            "social":rng.uniform(18,58),"active_sport":rng.uniform(3,26),
            "interest_reading":rng.uniform(4,28),"craft":rng.uniform(1,17),
            "personal_learning":rng.uniform(0,12),"other_leisure":rng.uniform(11,31),
            "tv":rng.uniform(104,160),"games":rng.uniform(7,29),"leisure_computer":rng.uniform(6,22),
            "leisure_travel":rng.uniform(6,17),"sleep":rng.uniform(456,513),"personal_care":rng.uniform(76,102),
            "job_search":rng.uniform(0,8) if not employed else rng.uniform(0,1.6),
            "ambiguous_selected_context":rng.uniform(.5,2.9),
        }
        initial["other_daily"] = 1440-sum(initial.values())
        people.append(DiaryPerson(age,employed,income,parent,caregiver,*[rng.random() for _ in range(6)],
                                  rng.gauss(0,.049),initial))
    standard = weights(people,config["age_weights"])
    targets = (("working","work"),("commuting","work_travel"),("tv","tv"),("household","household"))
    for label,key in targets:
        observed = sum(p.before[label]*w for p,w in zip(people,standard,strict=True))
        scale = config["reference"][key]/observed
        for p in people:
            p.before[label]*=scale
    leisure = sum(sum_keys(p.before,BROAD)*w for p,w in zip(people,standard,strict=True))
    other = sum(p.before["other_leisure"]*w for p,w in zip(people,standard,strict=True))
    scale = (config["reference"]["broad_leisure"]-(leisure-other))/other
    for p in people:
        p.before["other_leisure"]*=scale
        remainder = 1440 - sum(v for label, v in p.before.items() if label!="other_daily")
        if remainder < 20:
            available = p.before["sleep"]-368+p.before["personal_care"]-54
            cut = 20 - remainder
            if available < cut:
                raise ValueError("Generated primary activities exceed the daily budget")
            p.before["sleep"] -= cut * (p.before["sleep"]-368)/available
            p.before["personal_care"] -= cut * (p.before["personal_care"]-54)/available
            remainder = 20
        p.before["other_daily"]=remainder
    return people,standard


def later(p, plan, weekly):
    """Allocate released primary minutes exactly once."""
    day = p.before.copy()
    on_work = p.employed and p.work_access<plan["work_access"]
    at_home = p.home_access<plan["home_access"]
    on_interests = p.interest_access<plan["interest_access"]
    work = min(day["working"],weekly*60/7) if on_work else 0
    gross_home = min(day["household"],plan["gross_home_hours"]*60/7) if at_home else 0
    oversight = min(gross_home,plan["oversight_hours"]*60/7) if at_home else 0
    home = gross_home-oversight
    day["working"]-=work
    day["household"]-=gross_home
    day["care_admin"]+=oversight

    selected_broad = work*plan["work_uses"][0]+home*plan["home_uses"][0]
    passive = work*plan["work_uses"][1]+home*plan["home_uses"][1]
    direct_care = work*plan["work_uses"][2]+home*plan["home_uses"][2]
    learning = work*plan["work_uses"][3]+home*plan["home_uses"][3]
    search = work*plan.get("job_search_fraction",0)
    unused = work+home-selected_broad-passive-direct_care-learning-search
    day["sleep"]+=unused*.65
    day["personal_care"]+=unused*.35
    day["job_search"]+=search
    day["direct_care"]+=direct_care
    day["personal_learning"]+=learning
    day["tv"]+=passive*.68
    day["games"]+=passive*.19
    day["leisure_computer"]+=passive*.13
    switched = min(day["tv"],plan["passive_to_selected"]) if on_interests else 0
    day["tv"]-=switched
    for key,fraction in zip(SELECTED_BROAD,(.37,.24,.14,.25),strict=True):
        day[key]+=(selected_broad+switched)*fraction

    ambiguity = min(day["social"],plan.get("unresolved_context_minutes",0))
    day["social"]-=ambiguity
    day["ambiguous_selected_context"]+=ambiguity
    broad = sum_keys(day,BROAD)+ambiguity
    before_broad = sum_keys(p.before,BROAD)
    has_protected_pay = p.income_rank<plan["pay_protected"]
    income_gain = plan["earnings_mix"]+p.income_noise-(.17 if on_work and not has_protected_pay else 0)
    wanted = p.desire_rank < plan["wanted_timing"]
    linked = p.evidence_rank < plan["linked_availability"]
    release = Release(on_work,at_home,on_interests,work,gross_home,oversight,home,broad-before_broad,
                      linked,wanted,income_gain>=0,ambiguity)
    return day,release


def weighted_change(data, weights):
    return sum(v*w for v,w in zip(data,weights,strict=True))/sum(weights)


def high_work_hours(people, weights, plan):
    for step in range(61):
        weekly = step/10
        expected = weighted_change((later(p,plan,weekly)[1].broad_gain for p in people),weights)
        if expected >= plan["goal_broad_leisure_gain"]:
            return weekly
    raise ValueError("High case requires more than six hours of protected release")


def classify(name, people, standard, config, plan, weekly):
    after, extras = zip(*(later(p,plan,weekly) for p in people),strict=True)
    broad_change = weighted_change((v.broad_gain for v in extras),standard)
    known_change = []
    ambiguity_values = []
    for p,day in zip(people,after,strict=True):
        known_change.append(sum_keys(day,SELECTED_LOWER)-sum_keys(p.before,SELECTED_LOWER))
        ambiguity_values.append((p.before["ambiguous_selected_context"],day["ambiguous_selected_context"]))
    selected = weighted_change(known_change,standard)
    selected_min = selected-weighted_change((x[0] for x in ambiguity_values),standard)
    selected_max = selected+weighted_change((x[1] for x in ambiguity_values),standard)
    qualified = 0
    positive = unknown = 0
    for row,w in zip(extras,standard,strict=True):
        gain = max(0,row.broad_gain)*w
        positive += gain
        if not row.linked:
            unknown += gain
        elif row.wanted_control and row.cash_preserved:
            qualified += gain
    wanted_min = qualified/positive if positive else 0
    wanted_max = (qualified+unknown)/positive if positive else 0
    broad_gate = "passes" if broad_change>=30 else "below"
    selected_gate = "passes" if selected_min>=15 else "unresolved" if selected_max>=15 else "below"
    strict = "below" if "below" in (broad_gate,selected_gate) else selected_gate
    stronger = "below" if strict=="below" or wanted_max<=.5 else "passes" if strict=="passes" and wanted_min>.5 else "unresolved"
    work_change = weighted_change((v.work_minutes for v in extras),standard)

    if strict=="passes":
        exclusive = "broad_leisure_and_selected_use"
    elif strict=="unresolved":
        exclusive = "selected_use_unresolved"
    elif broad_gate=="passes":
        exclusive = "broad_leisure_only"
    elif work_change>=30:
        exclusive = "work_decline_only"
    else:
        exclusive = "neither_threshold"

    revised_weights=weights(people,config["later_age_weights"])
    revised_broad = weighted_change((sum_keys(day,BROAD)+v.reclassified_broad_minutes
                                    for day,v in zip(after,extras,strict=True)),revised_weights)
    results = {
        "case":name,"weekly_minutes_released_per_covered_worker":round(weekly*60,5),
        "covered_work_share_all_adults":round(weighted_change((v.work_access for v in extras),standard),8),
        "home_support_access_share_all_adults":round(weighted_change((v.home_access for v in extras),standard),8),
        "elective_activity_access_share_all_adults":round(weighted_change((v.interest_access for v in extras),standard),8),
        "work_reduction_primary_daily":round(work_change,6),
        "gross_home_release_daily":round(weighted_change((v.gross_home_minutes for v in extras),standard),6),
        "home_coordination_oversight_daily":round(weighted_change((v.oversight_minutes for v in extras),standard),6),
        "net_released_home_daily":round(weighted_change((v.net_home_minutes for v in extras),standard),6),
        "broad_leisure_increase":round(broad_change,6),
        "broad_increase_using_2024_only":round(config["reference"]["broad_leisure"]+broad_change-config["reference"]["broad_leisure_2024"],6),
        "broad_increase_later_age_weights":round(revised_broad-config["reference"]["broad_leisure"],6),
        "selected_confirmed_increase":round(selected,6),"selected_change_lower":round(selected_min,6),
        "selected_change_upper":round(selected_max,6),"wanted_protected_share_lower":round(wanted_min,6),
        "wanted_protected_share_upper":round(wanted_max,6),"broad_gate":broad_gate,"selected_gate":selected_gate,
        "wanted_protected_variant":stronger,"exclusive_result":exclusive
    }
    components = [{"case":name,"activity":key,
                   "earlier_minutes":round(weighted_change((p.before[key] for p in people),standard),6),
                   "later_minutes":round(weighted_change((d[key] for d in after),standard),6)}
                  for key in people[0].before]
    components.append({"case":name,"activity":"broad_less_passive_and_travel",
                       "earlier_minutes":round(weighted_change((sum_keys(p.before,BROAD)-sum_keys(p.before,PASSIVE_AND_TRAVEL) for p in people),standard),6),
                       "later_minutes":round(weighted_change((sum_keys(d,BROAD)+e.reclassified_broad_minutes-sum_keys(d,PASSIVE_AND_TRAVEL)
                                                              for d,e in zip(after,extras,strict=True)),standard),6)})
    strata=[]
    for feature in ("age","employed","income_band","parent","caregiver"):
        for key in sorted({getattr(p,feature) for p in people}):
            group = [(v.broad_gain,w,v.work_minutes,sum_keys(d,SELECTED_LOWER)-sum_keys(p.before,SELECTED_LOWER),
                      max(0,v.broad_gain)*(v.linked and v.wanted_control and v.cash_preserved))
                     for p,d,v,w in zip(people,after,extras,standard,strict=True)
                     if getattr(p,feature)==key]
            width=sum(row[1] for row in group)
            gain=sum(max(0,row[0])*row[1] for row in group)
            strata.append({"case":name,"dimension":feature,"group":key,"fixture_adults":len(group),"weighted_share":round(width,7),
                           "broad_gain":round(sum(r[0]*r[1] for r in group)/width,6),
                           "work_reduction":round(sum(r[2]*r[1] for r in group)/width,6),
                           "known_selected_gain":round(sum(r[3]*r[1] for r in group)/width,6),
                           "wanted_protected_share_lower":round(sum(r[4]*r[1] for r in group)/gain,6) if gain else 0})
    return results,components,strata
