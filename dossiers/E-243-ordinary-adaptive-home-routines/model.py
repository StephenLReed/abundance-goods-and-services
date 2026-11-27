"""Replay adaptive routine evidence, adoption, cash and field qualification."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from acceptance import fixture, mood_measure, qualifying_cohort
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("depicted_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


def commercial(offers):
    for p in offers:
        term=dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in SCENARIOS:
            offer={**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                   "fixed_opex_annual_growth":.025}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us,ex=plan_account_sales(offer,case,YEARS)
            if late:
                share=1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i]=round(us[i]*share),round(ex[i]*share)
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**row)


def markets(offers):
    for p in offers:
        us,ex,price=p["us_buyers"],p["export_buyers"],p["annual_us_fee"]
        yield dict(offer=p["offer"],assumed_us_buyers=us,assumed_global_buyers=us+ex,annual_us_TAM=us*price,
                   annual_global_TAM=round((us+ex*p["export_price_fraction"])*price))


def proof(p):
    homes = tuple(fixture(provider, index, index < p[f"pass_{provider}"], index < p[f"learned_{provider}"])
                  for provider in ("a", "b") for index in range(20))
    manual = tuple(fixture("manual-" + provider, index, index < p[f"manual_{provider}"], False, True)
                   for provider in ("a", "b") for index in range(20))
    ordinary = qualifying_cohort(homes, "ordinary")
    learned = qualifying_cohort(homes, "learned")
    invoked = qualifying_cohort(manual, "invoked")
    blocks = {}
    for number, home in enumerate(ordinary):
        hits = min(12, p["mood_correct_minor"] + number % 3 - 1)
        false_alarms = (2 if p["case"] == "high" else 5) + number % 2
        blocks[home.identifier] = [("soft" if i < 12 else "usual",
                                    "soft" if i < hits or 12 <= i < 12 + false_alarms else "usual",
                                    "soft" if i < 5 or 20 <= i < 23 + number % 2 else "usual",
                                    "usual") for i in range(30)]
    mood, fixed, common, fixed_floor, common_floor = mood_measure(blocks)
    return dict(case=p["case"],enrolled=len(homes),passed_home_a=sum(h.passes("ordinary") for h in homes if h.provider=="a"),
                passed_home_b=sum(h.passes("ordinary") for h in homes if h.provider=="b"),selected=len(ordinary),
                selected_retrofit=sum(h.retrofit for h in ordinary),ordinary=bool(ordinary),learned=bool(learned),
                mood_holdout=bool(ordinary and mood),fixed_advantage=fixed,common_advantage=common,
                fixed_joint_lower=fixed_floor,common_joint_lower=common_floor,invoked=bool(invoked),
                ordered="ordinary" if ordinary else "invoked" if invoked else "none")


def adoption(cases):
    reach = (.02,.057,.112,.188,.31,.465,.65,.82,1,1.16)
    for p in cases:
        active = p["compatible"] * p["paid_or_bundled"] * p["flex_use"]
        previous = 0
        for year, m in enumerate(reach, 2028):
            lives = min(round(active*m), p["occupied_homes"])
            fresh_installs = max(0, lives - round(.94 * previous))
            previous = lives
            yield dict(case=p["case"],year=year,us_homes=p["occupied_homes"],physical_active=lives,
                       learned=round(lives*p["learned_share"]),mood_option=round(lives*p["mood_share"]),
                       new_or_replacement_installations=fresh_installs,
                       onsite_hours=round(fresh_installs*.20*1.40),
                       household_fraction=round(lives/p["occupied_homes"],6),
                       compatibility_required_for_high=round(p["active_goal"]/(p["paid_or_bundled"]*p["flex_use"])),
                       planning_threshold_at_1_percent=round(p["occupied_homes"]*.01))


def sensitivity():
    for context in (.80, .90, .97):
        for each in (.94, .98, .996):
            yield dict(context_accuracy=context,per_output_reliability=each,
                       all_physical_independent=round(context*each**2,5),
                       correlation_lower=round(context*max(0,2*each-1),5),
                       correlation_upper=round(context*each,5))


def costs():
    """First-year incremental costs in real 2026 dollars."""
    cases=(("retrofit_kit",170,155,125,90,65,64),("installed_room",190,248,239,440,129,115),
           ("personal_comfort_extension",170,155,350,580,127,110),
           ("reuses_compatible_equipment",145,0,115,85,48,64))
    for name,hub,accessories,sensors,install,rework,service in cases:
        total=hub+accessories+sensors+install+rework+service
        yield dict(offer=name,hub=hub,actuators=accessories,sensors_or_adapter=sensors,install=install,
                   rework_reserve=rework,year_one_service=service,full_us_price=total,
                   max_extra_at_protocol_cap=1500-total,eligible_on_model_price=total<=1500)


def forecast():
    rows=(("source_central",.9620,.7004,.5094,.2919,.1600,.2120,.4126),
          ("source_range_low",.8910,.4744,.2619,.0951,.0425,.0662,.2282),
          ("source_range_high",.9917,.8694,.7522,.5822,.3872,.5110,.5351))
    for name,preset,exceptions,ordinary,learned,mood,national,invoked in rows:
        yield dict(source_case=name,preset=preset,repeated_deviations=exceptions,ordinary=ordinary,
                   learned=learned,mood_setting=mood,representative_reach=national,ordered_invoked=invoked)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    results=dict(qualification_2036=[proof(x) for x in cases],adoption=list(adoption(cases)),
                 market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 physical_sensitivity=list(sensitivity()),installed_price=list(costs()),approved_forecast=list(forecast()))
    for name,rows in results.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__ == "__main__":
    main()
