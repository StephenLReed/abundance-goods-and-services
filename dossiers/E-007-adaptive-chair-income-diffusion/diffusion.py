"""Replay signed diffusion scenarios and a series-world capacity-constrained backcast."""

from collections import namedtuple
import csv
from math import ceil, floor
from pathlib import Path


HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "E-001-continuously-adaptive-fit-chair" / "projections"
BASE_HOMES = 134_063_422
END = 2036
Deployment = namedtuple("Deployment", "launch starts stock_loss")
DEPLOYMENTS = {
    "specialty": Deployment(2034,(.001,.002,.004,.009,.024),.10),
    "premium": Deployment(2032,(.006,.012,.022,.045,.10),.065),
    "midmarket": Deployment(2030,(.022,.034,.055,.084,.125),.045),
    "affordable": Deployment(2029,(.075,.096,.114,.138,.164),.035),
    "broad": Deployment(2028,(.107,.127,.147,.174,.199),.03),
    "mass": Deployment(2028,(.164,.189,.208,.227,.256),.025),
}
FORECAST_WEIGHTS = {
    "restricted": ((.45,.38,.149,.016,.004,.001),.64),
    "central": ((.20,.37,.33,.060,.025,.015),.78),
    "fast_manufacturing": ((.08,.22,.32,.115,.145,.12),.90),
}


def parent(filename):
    with (PARENT / f"{filename}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def count_homes(year, growth=.007):
    return BASE_HOMES * (1 + growth) ** (year - 2025)


def income_frame(year):
    n = round(count_homes(year))
    sizes = [n // 5] * 5
    sizes[-1] += n - sum(sizes)
    return sizes


def source_route(case, path, growth=.007):
    carried = (0,) * 5
    for year in range(path.launch, END + 1):
        total = count_homes(year,growth) / 5
        survived = tuple(stock * (1 - path.stock_loss) for stock in carried)
        ramp = min((year - path.launch + 1) / 3, 1)
        added = tuple((total - initial) * rate * ramp for initial,rate in zip(survived,path.starts,strict=True))
        carried = tuple(a + b for a,b in zip(survived,added,strict=True))
        for rank,(stock, new, old, kept) in enumerate(zip(carried,added,(s/(1-path.stock_loss) for s in survived),survived,strict=True),1):
            yield {"case":case,"year":year,"income_fifth":rank,"rank_frame":total,"previous_active":old,
                   "net_new_and_returned_distinct_homes":new,"end_active":stock,"rank_share":stock/total,"deficit_from_stock_loss":old-kept}


def source_forecast(routes):
    parent_paid = {r["case"]:float(r["main_with_paid_field"]) for r in parent("source_forecast")}
    final = {k:[r["rank_share"] for r in rows if r["year"] == END] for k,rows in routes.items()}
    for case,(weights,manual) in FORECAST_WEIGHTS.items():
        prior = parent_paid[case]
        conditional = list(zip((final[k] for k in DEPLOYMENTS),weights,strict=True))
        by_tier = {f"every_quintile_at_{int(t*100)}Pct":prior*sum(w for rates,w in conditional if min(rates)>=t) for t in (.01,.10,.30,.50,.70)}
        primary = by_tier["every_quintile_at_50Pct"]
        national = prior*sum(w for rates,w in conditional if sum(rates)/5>=.50)
        alternative = (1-primary)*manual
        yield {"case":case,"exact_e001_paid":prior,**by_tier,"national_at_50Pct":national,
               "matched_manual_after_exact_main_fails":alternative,"autonomous_ordered_share":primary/(primary+alternative)}


def source_summary(routes):
    for k, rows in routes.items():
        finale = [r for r in rows if r["year"] == END]
        by_year = {y:sum(r["net_new_and_returned_distinct_homes"] for r in rows if r["year"]==y) for y in {r["year"] for r in rows}}
        peak = max(by_year, key=by_year.get)
        yield {"route":k,"first_eligible_paid_year":rows[0]["year"],"q1_end":finale[0]["rank_share"],"q5_end":finale[-1]["rank_share"],
               "us_distinct_active_homes":round(sum(r["end_active"] for r in finale)),"cumulative_household_starts":round(sum(by_year.values())),
               "peak_year":peak,"peak_first_and_returned_homes":round(by_year[peak]),"peak_virgin_if_all_new_plus_12_percent":round(1.12*by_year[peak])}


def high_targets():
    return {
        2027:(0,0,0,0,0), 2028:(.002,.0035,.006,.010,.020),
        2030:(.023,.040,.055,.070,.110), 2032:(.10,.15,.20,.26,.40),
        2034:(.38,.45,.52,.61,.76), 2036:(.734,.76,.79,.82,.85),
    }


def high_at(year):
    milestones = high_targets()
    if year in milestones:
        return milestones[year]
    years = sorted(milestones)
    past = max(y for y in years if y < year)
    future = min(y for y in years if y > year)
    progress = (year - past) / (future - past)
    return tuple(p + (q - p) * progress for p,q in zip(milestones[past],milestones[future],strict=True))


def portfolio_adoption(routes):
    earlier = {(r["case"],int(r["original_income_rank_fifth"])):int(r["homes_using_qualified_functional_fit"])
               for r in parent("adoption_by_income_rank")}
    earlier_trajectory = {int(r["year"]):int(r["year_end_in_active_use"]) for r in parent("series_high_backcast")
                          if r["scope"]=="functional_homes" and r["annual_verified_active_retention"]=="0.97"}
    for case in ("base","central","series_high"):
        old = (0,) * 5
        churn = {"base":.10,"central":.065,"series_high":.028}[case]
        if case=="series_high":
            shares = {y:high_at(y) for y in range(2028,END+1)}
        else:
            path = routes["specialty" if case == "base" else "premium"]
            shares = {y:tuple(r["rank_share"] for r in path if r["year"]==y) for y in {r["year"] for r in path}}
        for year, rates in sorted(shares.items()):
            rows = []
            for rank,(size,p,prior) in enumerate(zip(income_frame(year),rates,old,strict=True),1):
                active = round(size * p)
                lost = round(prior * churn)
                qualified = active - prior + lost
                assert qualified >= 0
                if year == END:
                    assert active<=earlier[case,rank]
                rows.append({"case":case,"year":year,"income_rank_fifth":rank,"original_occupied_rank_frame":size,
                             "annual_active_home_attrition":churn,"still_active_same_or_replaced_primary_item":prior-lost,
                             "removed_from_active_or_left_rank":lost,"first_or_renewed_qualification_of_prior_nonactive_homes":qualified,
                             "distinct_active_homes_at_year_end":active,"actual_qualified_share":active/size,
                             "e001_2036_prior_rank_qualifying_cap":earlier[case,rank] if year == END else ""})
            old = tuple(r["distinct_active_homes_at_year_end"] for r in rows)
            if case=="series_high" and year in earlier_trajectory:
                assert sum(old)<=earlier_trajectory[year]
            yield from rows
