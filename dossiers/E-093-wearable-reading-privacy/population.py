"""Classify disjoint synthetic person bundles from audited device combinations."""

from fractions import Fraction
from math import ceil, floor


PATHS = ("strict", "managed", "local", "any_strict")


def classify(states, path):
    strict = [x["strict"] for x in states]
    if path == "any_strict":
        return "passes" if "passes" in strict else "unresolved" if "unresolved" in strict else "below"
    if path != "managed":
        results = [x[path] for x in states]
        return "below" if "below" in results else "unresolved" if "unresolved" in results else "passes"
    private_or_managed = [("passes" if "passes" in (x["strict"],x["managed"]) else
                           "unresolved" if "unresolved" in (x["strict"],x["managed"]) else "below") for x in states]
    managed = [x["managed"] for x in states]
    if "below" in private_or_managed or all(x=="below" for x in managed):
        return "below"
    return "passes" if "unresolved" not in private_or_managed and "passes" in managed else "unresolved"


def move(groups, source, destination, amount):
    groups[source]["count"] -= amount
    groups[destination]["count"] += amount


def divide(total, fractions):
    values=[floor(total*x) for x in fractions]
    scrap=total-sum(values)
    return [x+int(i<scrap) for i,x in enumerate(values)]


def build_worlds(config, audit):
    settings=config["people"]
    limits=config["limits"]
    original={n:{**plan} for n,plan in settings["groups"].items()}
    fixed=sum(g["count"] for g in original.values() if g["count"] is not None)
    definite=settings["total_definite_eligible"]
    uncertain=settings["unlinked_possible_eligible"]
    original["legacy_rest"]["count"]=definite-fixed
    known_strict=sum(g["count"] for g in original.values() if classify([audit[n] for n in g["devices"]],"strict")=="passes")
    target=ceil((definite+uncertain)*Fraction(str(limits["high_lower_share"])))
    financed_increment=max(0,target-known_strict)
    solo=round(financed_increment*settings["high_single_conversion_share"])
    combined=financed_increment-solo
    high={n:{**g} for n,g in original.items()}
    move(high,"managed_single","single_strict",solo)
    move(high,"managed_pair","two_strict",combined)
    replacement={n:{**g} for n,g in high.items()}
    distinct=int(high["single_strict"]["count"]*settings["more_companion_managed_share"])
    move(replacement,"single_strict","strict_and_managed",distinct)
    local_led={n:{**g} for n,g in original.items()}
    move(local_led,"managed_single","local_single",460000)
    runs=[
        ("base",original,settings["base_substitutions"],5,uncertain),
        ("central",original,{},5,uncertain),
        ("depicted_high",high,{},5,uncertain),
        ("local_only_leads",local_led,{"strict":"local","managed":"legacy"},5,uncertain),
        ("companions_remain_managed",replacement,{},5,uncertain),
        ("limited_geography",high,{},2,uncertain),
        ("coverage_ambiguous",high,{"strict":"unknown"},5,uncertain),
        ("uncertain_denominator",high,{},5,2500000),
    ]
    runs.extend((f"high_{stack}",high,{"strict":stack},5,uncertain) for stack in config["stacks"]
                if stack not in {"strict","managed","local","legacy","unknown"})
    return runs, financed_increment


def score_worlds(config, audit):
    spec=config["people"]
    limits=config["limits"]
    runs, increment=build_worlds(config,audit)
    group_rows, geographical, gates=[],[],[]
    for name,groups,replacements,geo_scope,possible in runs:
        paths={p:{"passes":0,"unresolved":0,"below":0} for p in PATHS}
        for group,plan in groups.items():
            devices=[replacements.get(stack,stack) for stack in plan["devices"]]
            statuses={path:classify([audit[stack] for stack in devices],path) for path in paths}
            for path,status in statuses.items():
                paths[path][status]+=plan["count"]
            group_rows.append({"scenario":name,"group":group,"distinct_persons":plan["count"],"device_count":len(devices),
                               "device_stack_1":devices[0],"device_stack_2":devices[1] if len(devices)>1 else "",**statuses})
        definite=sum(g["count"] for g in groups.values())
        effective=definite+possible
        scored={}
        for path,cases in paths.items():
            coverage=cases["passes"]
            upper=coverage+cases["unresolved"]+possible
            geo=narrow_geography(spec,coverage,geo_scope if path=="strict" else len(spec["geographies"]))
            for division,users in geo:
                geographical.append({"scenario":name,"path":path,"division":division,"certain_users":users})
            divisions=sum(users>0 for _,users in geo)
            lower=coverage/effective
            upper_share=upper/effective
            region_cap=geo_scope if path=="strict" else len(spec["geographies"])

            def status(share_floor):
                min_people=limits["users"]
                min_regions=limits["divisions"]
                if upper<min_people or region_cap<min_regions or upper_share<share_floor:
                    return "below"
                return "passes" if coverage>=min_people and divisions>=min_regions and lower>=share_floor else "unresolved"
            scored[path]=status(limits["share"])
            gates.append({"scenario":name,"path":path,"definite_eligible_person_years":definite,
                          "additional_potential_eligible":possible,"definite_protected_patients":coverage,
                          "definite_eligible_unresolved_path":cases["unresolved"],
                          "upper_possible_protected_patients":upper,"qualified_divisions":divisions,
                          "share_lower":round(lower,7),"share_upper":round(upper_share,7),"min_scale_only":status(0),
                          "one_pct":status(.01),"ten_pct":scored[path],"twenty_five_pct":status(.25)})
        ranking=next((p for p in ("strict","managed","local") if scored[p]=="passes"),"remaining")
        if ranking!="strict" and scored["strict"]=="unresolved":
            ranking="higher_path_unresolved_with_"+ranking
        for entry in gates[-len(PATHS):]:
            entry["highest_supported_path"]=ranking
            entry["increment_from_central_to_depicted"]=increment if name=="depicted_high" else 0
    return group_rows,geographical,gates


def narrow_geography(settings, total, scope):
    fractions=settings["geography_shares"][:scope]
    scaled=[x/sum(fractions) for x in fractions]
    return list(zip(settings["geographies"][:scope],divide(total,scaled),strict=True))


def qualify_records(config, audit):
    """Adjudicate a small distinct-day fixture separately from national extrapolation."""
    fixtures = (
        ("device_meets_minimum",True,True,[(30,True,True,"strict")]),
        ("short_run_companion",True,True,[(30,True,True,"strict"),(29,True,True,"managed")]),
        ("sustained_companion",True,True,[(30,True,True,"strict"),(30,True,True,"managed")]),
        ("only_wellness",True,True,[(91,False,True,"strict")]),
        ("clinical_and_wellness",True,True,[(41,True,True,"strict"),(91,False,True,"legacy")]),
        ("unverified_readings",True,True,[(91,True,False,"strict")]),
        ("two_short_device_histories",True,True,[(29,True,True,"strict"),(27,True,True,"strict")]),
        ("not_an_adult",False,True,[(75,True,True,"strict")]),
        ("not_us_resident",True,False,[(75,True,True,"strict")]),
        ("unaudited_sustained_companion",True,True,[(85,True,True,"strict"),(66,True,True,"unknown")]),
    )
    minimum=config["limits"]["sustained_reading_days"]
    for name,adult,resident,devices in fixtures:
        observed_days=[d for d,clinical,authenticated,_ in devices if clinical and authenticated]
        qualifying=[audit[stack] for days,clinical,authenticated,stack in devices
                    if adult and resident and clinical and authenticated and days>=minimum]
        yield {"case":name,"adult":adult,"us_resident":resident,"device_records":len(devices),
               "max_distinct_authenticated_clinical_days":max(observed_days,default=0),
               "qualifying_systems":len(qualifying),"in_person_year_denominator":bool(qualifying),
               "strict":"outside" if not qualifying else classify(qualifying,"strict"),
               "any_strict":"outside" if not qualifying else classify(qualifying,"any_strict")}
