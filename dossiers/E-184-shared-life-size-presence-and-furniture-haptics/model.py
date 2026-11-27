"""Replay grouped life-size presence, same-call furniture cues and costs."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import geometry, room_cost, timing
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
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


def adoption(inputs):
    for p in inputs:
        for year,scale in enumerate(RAMP,2028):
            count=lambda key:round(p[key]*scale)
            def enough(key):
                return min(count(key+"_q2"),count(key+"_q4"))>=1000
            paid=p["providers"]>=2 and count("min_provider_homes")>=100
            image=(paid and enough("image") and p["max_video_p95"]<=250
                   and min(p["min_alignment"],p["min_room_viewing"])>=.90)
            touch=(paid and enough("touch") and p["max_cue_p95"]<=250 and p["min_cue_cell"]>=.90
                   and p["synchronized_share"]>=.95 and p["unauthorized_activation"]==0)
            joint=image and touch and enough("joint") and p["original_joint_first"]>=.90
            depth=image and enough("depth") and bool(p["stable_multiview"]) and p["multi_view_share"]>=.90
            yield dict(case=p["case"],calendar_year=year,paid_image_candidates_q4=count("image_q4"),
                       paid_touch_candidates_q4=count("touch_q4"),paid_joint_candidates_q4=count("joint_q4"),
                       paid_joint_depth_candidates_q4=count("depth_joint_q4"),image=image,touch=touch,joint=joint,
                       depth=depth,joint_depth=joint and depth and enough("depth_joint"),
                       verified_cue_benefit=joint and p["communication_gain"]>=.10 and p["comm_gain_lower"]>0,
                       reach=joint and bool(p["representative"]) and min(
                           count("joint_q2"),count("joint_q4"))>=.01*p["occupied_us_homes"])


def forecast():
    rows=(("restricted",27.340,23.636,9.163,3.446,1.277,.733,.550,79.937,10.573,10.284),
          ("central",60.750,57.990,39.240,29.678,13.939,12.949,7.063,57.114,3.573,40.725),
          ("fast_transfer",88.920,84.772,76.580,69.784,59.226,46.714,39.056,22.717,.696,77.122))
    fields=("image","touch","joint","depth","joint_depth","benefit","reach","ordered_screen","ordered_video","exact_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 geometry_and_bandwidth=list(geometry()),cue_timing=list(timing()),installed_and_operating=list(room_cost()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
