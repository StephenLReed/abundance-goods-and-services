"""Calculate fixed-vintage mortality and evaluate the original specified causes."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from statistics import mean

AGES=("<1","1-4","5-14","15-24","25-34","35-44","45-54","55-64","65-74","75-84","85+")
STANDARD=(3794901,15191619,39976619,38076743,37233437,44659185,37030152,23961506,18135514,12314793,4259173)
CODES={"heart":"I00–I09,I11,I13,I20–I51","cancer":"C00–C97",
       "injury":"V01–X59,Y85–Y86","stroke":"I60–I69"}
BASE={"heart":159.85,"cancer":140.60,"injury":57.80,"stroke":38.80,"all_cause":736.30}


@dataclass(frozen=True)
class AgeBand:
    group: str
    resident_population: int
    total_deaths: int
    causes: dict[str,int]


def standardize(bands):
    rows={b.group:b for b in bands}
    if len(bands)!=len(rows) or set(rows)!=set(AGES):
        raise ValueError("One complete national row is required per fixed age group")
    for row in rows.values():
        if (row.resident_population<=0 or set(row.causes)!=set(CODES)
                or min(row.total_deaths,*row.causes.values())<0
                or sum(row.causes.values())>row.total_deaths or row.total_deaths>row.resident_population):
            raise ValueError("Invalid disjoint underlying-cause registration")
    keys=(*CODES,"all_cause")
    rates={}
    for k in keys:
        def age_rate(group):
            band=rows[group]
            count=band.total_deaths if k=="all_cause" else band.causes[k]
            return (Decimal(100000)*count/band.resident_population).quantize(Decimal(".1"),rounding=ROUND_HALF_UP)
        weighted=sum(age_rate(g)*w for g,w in zip(AGES,STANDARD))/sum(STANDARD)
        rates[k]=float(weighted.quantize(Decimal(".1"),rounding=ROUND_HALF_UP))
    return rates


@dataclass(frozen=True)
class Release:
    year: int
    standardized_rates: dict[str,float]
    final_full_registration_or_equivalent: bool
    fifty_states_dc_residents_and_fixed_year_2000_standard: bool
    codes: dict[str,str]
    independent_continuity_audit: bool
    available_by_september_2038: bool

    def valid(self):
        return (self.final_full_registration_or_equivalent and self.fifty_states_dc_residents_and_fixed_year_2000_standard
                and self.codes==CODES and self.independent_continuity_audit and self.available_by_september_2038
                and set(self.standardized_rates)==set(BASE) and min(self.standardized_rates.values())>=0
                and sum(self.standardized_rates[k] for k in CODES)<=self.standardized_rates["all_cause"]+.25)


def evaluate(releases):
    rows={r.year:r for r in releases}
    if len(releases)!=len(rows) or set(rows)!={2035,2036} or not all(r.valid() for r in rows.values()):
        return {"valid":False,"main":False}
    end={k:mean(r.standardized_rates[k] for r in rows.values()) for k in BASE}
    rare=sum(end[k]<=min(25,BASE[k]*.5) for k in CODES)
    modest=sum(end[k]<=.85*BASE[k] for k in CODES)
    all_gate=end["all_cause"]<=515.41
    main=all_gate and rare>=3
    middle=not main and end["all_cause"]<=.92*BASE["all_cause"] and modest>=2
    return dict(valid=True,**end,qualifying_cause_count=rare,all_cause_gate=all_gate,two_and_all_cause=rare>=2 and all_gate,
                main=main,ordered_moderate=middle,ordered_concentrated=not main and not middle and rare>=1)
