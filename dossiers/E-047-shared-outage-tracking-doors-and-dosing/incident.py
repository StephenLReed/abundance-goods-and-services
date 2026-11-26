"""Adjudicate synthetic read-only outage evidence and original service opportunities."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from fractions import Fraction

ORIGIN = datetime(2036, 1, 1, tzinfo=timezone.utc)
YEAR_MINUTES = (datetime(2037, 1, 1, tzinfo=timezone.utc) - ORIGIN).days * 1440
WINDOW = 240
SCALE = 25000
TYPES = ("location", "door", "clinical")


@dataclass(frozen=True)
class Exposure:
    """A disjoint, pre-registered slice of the original exposure frame."""
    group: str
    unit: str
    count: int
    unavailable: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class Incident:
    name: str
    region: str
    exposure: tuple[Exposure, ...]
    location_roster: int
    doorway_roster: int
    unrelated_occupied_sites: int
    regular_dosing_patients: int
    frozen_before_event: bool | None = True
    real_independent_observation: bool = True
    prescribed_region_in_50_states_dc: bool = True
    independent_shared_cause: bool | None = True
    independent_controls_exclude_preexisting_faults: bool | None = True


@dataclass(frozen=True)
class Opportunity:
    event: str
    region: str
    identifier: str
    subject: str
    domain: str
    minute: int | None
    preperiod_scope: bool | None = True
    lawful_and_due: bool | None = True
    independently_expected: bool | None = True
    result: str = "verified_timely"
    observed_outcome: bool = True
    same_external_cause: bool | None = True
    practicable_appropriate_manual_route: bool | None = None
    independently_local_safe_access_and_egress: bool | None = None
    clinician_needed_alert_missed: bool | None = False
    exact_e091_eligible: bool = False
    severe_outcome_observed: bool = False


def merged(intervals):
    combined = []
    for start, end in sorted(intervals):
        if end <= start:
            raise ValueError("Invalid independent trace interval.")
        if combined and start <= combined[-1][1]:
            combined[-1] = (combined[-1][0], max(end, combined[-1][1]))
        else:
            combined.append((start, end))
    return combined


def first_four_hours(event):
    if not (event.real_independent_observation and event.prescribed_region_in_50_states_dc):
        return None
    starts = {0}
    exposure = []
    if len({b.group for b in event.exposure}) != len(event.exposure):
        raise ValueError("The exposure frame must have disjoint original groups.")
    for group in event.exposure:
        if group.unit not in {"electricity_accounts", "active_endpoints"} or group.count < 0:
            raise ValueError("Unsupported exposure unit or count.")
        intervals = merged(group.unavailable)
        starts.update(a for a,_ in intervals if a >= 0)
        exposure.append((group, intervals))
    for start in sorted(starts):
        if start + WINDOW > YEAR_MINUTES:
            break
        counts = Counter()
        for group, periods in exposure:
            if any(a <= start and start + WINDOW <= b for a,b in periods):
                counts[group.unit] += group.count
        if max(counts.values(), default=0) >= SCALE:
            return start, counts["electricity_accounts"], counts["active_endpoints"]
    return None


def select(incidents):
    metrics, candidates = [], []
    for e in incidents:
        window = first_four_hours(e)
        footprint_minima = (e.location_roster >= 200 and e.doorway_roster >= 25 and e.unrelated_occupied_sites >= 5
                            and e.regular_dosing_patients >= 100)
        eligible = footprint_minima and e.frozen_before_event
        if window and eligible is not False:
            candidates.append((window[0], e.region, e.name, e, eligible))
        metrics.append({"incident":e.name, "canonical_region":e.region,"observed_actual":e.real_independent_observation,
                        "first_scale_slice_utc":str(ORIGIN+timedelta(minutes=window[0])) if window else "",
                        "continuous_electricity_accounts":window[1] if window else 0,
                        "continuous_active_endpoints":window[2] if window else 0,
                        "minimum_prior_rosters":footprint_minima,
                        "frozen_verified_before_incident":e.frozen_before_event})
    if not candidates:
        return None,None,"no_eligible_observed_event",metrics
    first = min(candidates, key=lambda x:x[:3])
    if first[4] is None:
        return first[3],first[0],"selection_unresolved",metrics
    return first[3],first[0],"selected_before_outcomes",metrics


def combine(*states):
    return "below" if "below" in states else "unresolved" if "unresolved" in states else "passes"


def bounded(known_yes, unknown, count, threshold, *, strict=False):
    if not count:
        return (0., 1., "unresolved")
    lower, upper = Fraction(known_yes,count), Fraction(known_yes+unknown,count)
    if strict:
        outcome = "passes" if lower>threshold else "below" if upper<=threshold else "unresolved"
    else:
        outcome = "passes" if lower>=threshold else "below" if upper<threshold else "unresolved"
    return float(lower),float(upper),outcome


def known_loss(row):
    """Return True, False or unknown for outage-attributed loss on the original outcome."""
    if not row.observed_outcome or row.result=="unresolved":
        return None
    allowed = {
        "location": {"verified_timely", "verified_timely_direct_confirmation"},
        "door": {"verified_automatic_timely"},
        "clinical": {"verified_administered", "verified_equivalent_treatment", "verified_planned_deferral"},
    }[row.domain]
    if row.result in allowed:
        return False
    return row.same_external_cause


def care_continues(row):
    if not row.observed_outcome or row.result=="unresolved":
        return None
    return row.result in {"verified_administered","verified_equivalent_treatment","verified_planned_deferral"}


def direct_location(row):
    if not row.observed_outcome or row.result=="unresolved":
        return None
    return row.result in {"verified_timely","verified_timely_direct_confirmation"}


def statuses(values, threshold, *, strict=False):
    return bounded(sum(v is True for v in values),sum(v is None for v in values),len(values),threshold,strict=strict)


def independent_route_among_affected(rows, field):
    known_affected = [a for a in rows if known_loss(a) is True]
    probably_affected = [a for a in rows if known_loss(a) is None]
    known_good = sum(getattr(a,field) is True for a in known_affected)
    known_bad = sum(getattr(a,field) is False for a in known_affected)
    potential_bad = sum(getattr(a,field) is not True for a in probably_affected)
    potential_good = sum(getattr(a,field) is not False for a in probably_affected)
    # Extremize over unknown exposure status while preserving observed route outcomes.
    low_denom = len(known_affected)+potential_bad
    high_denom = len(known_affected)+potential_good
    lower = Fraction(known_good,low_denom) if low_denom else Fraction(0)
    upper = 1-Fraction(known_bad,high_denom) if high_denom else Fraction(1)
    return float(lower),float(upper),"passes" if lower>=Fraction(95,100) else "below" if upper<Fraction(95,100) else "unresolved"


def evaluate(event, start, originals, e091_at_event, e091_national, settled_by_sep_2038=True):
    rows = {domain:[] for domain in TYPES}
    unresolved_eligibility = Counter()
    seen, patients = set(),set()
    for o in originals:
        eligibility=(o.preperiod_scope,o.lawful_and_due,o.independently_expected)
        if (o.event!=event.name or o.region!=event.region or False in eligibility
                or (o.minute is not None and not start<=o.minute<start+WINDOW)):
            continue
        if o.identifier in seen or (o.domain=="clinical" and o.subject in patients):
            raise ValueError("The locked opportunity list permits one case per original identifier and one dose per patient.")
        seen.add(o.identifier)
        if o.domain=="clinical":
            patients.add(o.subject)
        if None in eligibility or o.minute is None:
            unresolved_eligibility[o.domain]+=1
            o=replace(o,observed_outcome=False,practicable_appropriate_manual_route=None,
                      independently_local_safe_access_and_egress=None,clinician_needed_alert_missed=None)
        rows[o.domain].append(o)

    location,door,clinical = (rows[k] for k in TYPES)
    bounds = {k:statuses([known_loss(o) for o in rows[k]],Fraction(5 if k=="clinical" else 30,100)) for k in TYPES}
    for k in TYPES:
        if len(rows[k])-unresolved_eligibility[k]<100:
            bounds[k]=(0.,1.,"unresolved")
    literal_manual = independent_route_among_affected(door,"practicable_appropriate_manual_route")
    local_door = independent_route_among_affected(door,"independently_local_safe_access_and_egress")
    observed_alert_or_administration = []
    for r in clinical:
        actual = known_loss(r)
        observed_alert_or_administration.append(True if actual is True or (
            r.clinician_needed_alert_missed is True and r.same_external_cause is True
        ) else None if actual is None or (r.clinician_needed_alert_missed is None and r.same_external_cause is not False) or (
            r.clinician_needed_alert_missed is True and r.same_external_cause is None
        ) else False)
    alert = statuses(observed_alert_or_administration,Fraction(5,100))
    e091 = [o for o in clinical if o.exact_e091_eligible]
    e091_bounds = statuses([known_loss(o) for o in e091],Fraction(5,100))
    if sum(o.minute is not None and all((o.preperiod_scope,o.lawful_and_due,o.independently_expected)) for o in e091)<100:
        e091_bounds=(0.,1.,"unresolved")
    causal_flags=(event.independent_shared_cause,event.independent_controls_exclude_preexisting_faults)
    causal="below" if False in causal_flags else "unresolved" if None in causal_flags else "passes"
    evidence="passes" if settled_by_sep_2038 else "unresolved"
    common=combine(causal,evidence,bounds["location"][2],bounds["door"][2],literal_manual[2])
    exact=combine(common,bounds["clinical"][2])
    alert_variant=combine(common,alert[2] if len(clinical)-unresolved_eligibility["clinical"]>=100 else "unresolved")
    essential=combine(causal,evidence,local_door[2],
                      statuses([direct_location(r) for r in location],Fraction(1,2))[2],
                      statuses([care_continues(r) for r in clinical],Fraction(95,100),strict=True)[2],
                      "passes" if all(len(rows[k])-unresolved_eligibility[k]>=100 for k in TYPES) else "unresolved")
    platform = "below" if e091_at_event is False or e091_national is False else "unresolved" if None in (
        e091_at_event,e091_national) else "passes"
    result = {"regional_incident":event.name, "selected_region":event.region,
              "frozen_utc_four_hour_slice_start":str(ORIGIN+timedelta(minutes=start)),
              "original_locating_cases":len(location)-unresolved_eligibility["location"],
              "original_authorized_crossings":len(door)-unresolved_eligibility["door"],
              "original_patients_due":len(clinical)-unresolved_eligibility["clinical"],
              "possibly_eligible_location_cases":unresolved_eligibility["location"],
              "possibly_eligible_crossings":unresolved_eligibility["door"],
              "possibly_eligible_patient_cases":unresolved_eligibility["clinical"],
              "original_eligible_e091_patients":len(e091),"original_patients_with_severe_outcomes":sum(r.severe_outcome_observed for r in clinical),
              "location_loss_lower":bounds["location"][0],"location_loss_upper":bounds["location"][1],
              "automatic_door_loss_lower":bounds["door"][0],"automatic_door_loss_upper":bounds["door"][1],
              "affected_crossing_safe_manual_share_lower":literal_manual[0],"affected_crossing_safe_manual_share_upper":literal_manual[1],
              "actual_accepted_treatment_loss_lower":bounds["clinical"][0],"actual_accepted_treatment_loss_upper":bounds["clinical"][1],
              "alert_inclusive_loss_lower":alert[0],"alert_inclusive_loss_upper":alert[1],
              "same_external_cause_supported":causal,"exact_incident_gate":exact,"alert_inclusive_gate":alert_variant,
              "e091_strict_gate":combine(exact,platform,e091_bounds[2]),"independent_local_continuity_gate":essential}
    return result,[a for k in TYPES for a in rows[k]]


def sample(event,start=1000):
    rows=[]
    for i in range(120):
        clock=start+10+(i%100)
        auto_lost=i<63
        clinical_missed=i<10
        rows.extend((
            Opportunity(event.name,event.region,f"L{i}",f"dyad-{i}","location",clock,
                        result="stale" if i<56 else "verified_timely_direct_confirmation" if i<78 else "verified_timely"),
            Opportunity(event.name,event.region,f"A{i}",f"crossing-{i}","door",clock,
                        result="verified_manual_only" if auto_lost else "verified_automatic_timely",
                        practicable_appropriate_manual_route=i!=62,independently_local_safe_access_and_egress=i!=62),
            Opportunity(event.name,event.region,f"M{i}",f"patient-{i}","clinical",clock,
                        result="verified_missed" if clinical_missed else "verified_equivalent_treatment" if i<21
                        else "verified_planned_deferral" if i<24 else "verified_administered",
                        clinician_needed_alert_missed=i<28, exact_e091_eligible=i<104, severe_outcome_observed=i==0),
        ))
    return rows


def fixtures():
    standard=Incident("INC004","P-13",(Exposure("electric-A","electricity_accounts",28500,((1000,1360),)),),220,27,6,140)
    focal=sample(standard)
    early=replace(standard,name="INC001",exposure=(Exposure("early","electricity_accounts",30000,((140,420),)),))
    no_prior=replace(early,frozen_before_event=False)
    lower_geo=replace(standard,name="INC006",region="P-04")
    higher_id=replace(standard,name="INC005")
    endpoints=replace(standard,exposure=(Exposure("network","active_endpoints",25000,((1000,1140),(1140,1240))),))
    staggered=replace(standard,exposure=(Exposure("first","electricity_accounts",14000,((1000,1500),)),
                                        Exposure("second","electricity_accounts",12000,((1070,1400),))))
    rotating=replace(early,exposure=(Exposure("g1","electricity_accounts",25000,((100,260),)),
                                    Exposure("g2","electricity_accounts",30000,((250,405),))))
    mixed_unit=replace(early,exposure=(Exposure("utility","electricity_accounts",17500,((100,420),)),
                                      Exposure("provider","active_endpoints",23000,((100,420),))))
    incomplete_location=lambda o: replace(o,observed_outcome=False) if o.domain=="location" and int(o.identifier[1:]) in range(20,66) else o
    funded_care=lambda o: replace(o,result="verified_equivalent_treatment",severe_outcome_observed=False) if (
        o.domain=="clinical" and o.result=="verified_missed") else o
    obscure_cause=lambda o: replace(o,same_external_cause=None) if o.domain=="clinical" and o.result=="verified_missed" else o
    impassable=lambda o: replace(o,practicable_appropriate_manual_route=False,independently_local_safe_access_and_egress=False) if (
        o.domain=="door" and int(o.identifier[1:])<5) else o
    alert_only=[funded_care(o) for o in focal]
    clinical_boundary=[funded_care(o) if o.domain=="clinical" and int(o.identifier[1:])>=6 else o for o in focal]
    manual_boundary=[replace(o,result="verified_manual_only" if int(o.identifier[1:])<60 else "verified_automatic_timely",
                             practicable_appropriate_manual_route=int(o.identifier[1:])<57,
                             independently_local_safe_access_and_egress=int(o.identifier[1:])<57)
                     if o.domain=="door" else o for o in focal]
    unresolved_demand=[Opportunity(standard.name,standard.region,f"LM{i}",f"potential-dyad-{i}","location",None,
                                   independently_expected=None,result="unresolved") for i in range(74)]
    cases = (
        ("canon_high", [standard],focal,None,None,True,"INC004","passes","passes"),
        ("verified_e091_joint", [standard],focal,True,True,True,"INC004","passes","passes"),
        ("earlier_scale_without_prior_scope_is_skipped",[standard,no_prior],focal,True,True,True,"INC004","passes","passes"),
        ("earlier_uncertain_registration_blocks_selection",[standard,replace(early,frozen_before_event=None)],focal,True,True,True,"INC001","unresolved","unresolved"),
        ("first_eligible_wins_before_later_worse_outcomes",[standard,early],focal+[
            replace(o,clinician_needed_alert_missed=False) for o in map(funded_care,sample(early,140))],True,True,True,"INC001","below","below"),
        ("canonical_region_then_id_tie",[higher_id,standard,lower_geo],sample(lower_geo),True,True,True,"INC006","passes","passes"),
        ("lexicographic_id_in_same_region",[higher_id,standard],focal,True,True,True,"INC004","passes","passes"),
        ("rotating_batches_do_not_qualify",[rotating,standard],focal,True,True,True,"INC004","passes","passes"),
        ("electricity_and_endpoint_counts_cannot_be_added",[standard,mixed_unit],focal,True,True,True,"INC004","passes","passes"),
        ("same_endpoints_in_contiguous_segments_qualify",[endpoints],focal,True,True,True,"INC004","passes","passes"),
        ("wait_for_scale_before_freezing_first_four_hours",[staggered],sample(staggered,1070),True,True,True,"INC004","passes","passes"),
        ("isolated_drill_is_never_an_actual_incident",[replace(standard,real_independent_observation=False)],focal,True,True,True,"","unresolved","unresolved"),
        ("unaffiliated_service_faults_do_not_count",[replace(standard,independent_shared_cause=False)],focal,True,True,True,"INC004","below","below"),
        ("manually_inaccessible_doors_fail_literal_form",[standard],list(map(impassable,focal)),True,True,True,"INC004","below","below"),
        ("stale_location_cross_domain_missingness",[standard],list(map(incomplete_location,focal)),True,True,True,"INC004","unresolved","unresolved"),
        ("unresolved_original_demand_kept_in_bounds",[standard],focal+unresolved_demand,True,True,True,"INC004","unresolved","unresolved"),
        ("clinical_cause_unresolved",[standard],list(map(obscure_cause,focal)),True,True,True,"INC004","unresolved","passes"),
        ("alerts_lost_treatment_preserved",[standard],alert_only,True,True,True,"INC004","below","passes"),
        ("exactly_five_percent_actual_loss",[standard],clinical_boundary,True,True,True,"INC004","passes","passes"),
        ("exactly_ninety_five_percent_affected_manual",[standard],manual_boundary,True,True,True,"INC004","passes","passes"),
        ("late_clinical_onsets_retained_outside_slice",[standard],[replace(o,minute=1241) if o.domain=="clinical" and o.result=="verified_missed" else o for o in focal],True,True,True,"INC004","below","passes"),
        ("same_incident_wrong_polygon_cannot_fill_cohort",[standard],[replace(o,region="outside") if o.domain=="clinical" else o for o in focal],True,True,True,"INC004","unresolved","unresolved"),
        ("strict_patch_branch_needs_national_proof",[standard],focal,True,False,True,"INC004","passes","passes"),
        ("strict_patch_branch_preserves_eligible_minimum",[standard],
         [replace(o,exact_e091_eligible=False) if o.domain=="clinical" and int(o.identifier[1:])>=98 else o for o in focal],
         True,True,True,"INC004","passes","passes"),
        ("missing_accepted_evidence_by_sep_2038",[standard],focal,True,True,False,"INC004","unresolved","unresolved"),
    )
    choices, metrics, outcomes, examples = [],[],[],[]
    for label,events,evidence,runtime_patch,national_patch,settled,expected_id,expected_gate,expected_alert in cases:
        e,start,status,options = select(events)
        chosen=e.name if e else ""
        assert chosen==expected_id,(label,chosen)
        choices.extend({"fixture":label,**m} for m in options)
        if status!="selected_before_outcomes":
            metrics.append({"fixture":label,"selection":status,"selected":chosen,"exact_gate":"unresolved","alert_gate":"unresolved","e091_gate":"unresolved","alternative":"unresolved"})
            continue
        o,originals=evaluate(e,start,evidence,runtime_patch,national_patch,settled)
        assert o["exact_incident_gate"]==expected_gate and o["alert_inclusive_gate"]==expected_alert,(label,o)
        metrics.append({"fixture":label,"selection":status,"selected":chosen,"exact_gate":o["exact_incident_gate"],"alert_gate":o["alert_inclusive_gate"],
                        "e091_gate":o["e091_strict_gate"],"alternative":o["independent_local_continuity_gate"]})
        outcomes.append({"fixture":label,**o})
        if label in {"canon_high","alerts_lost_treatment_preserved","stale_location_cross_domain_missingness"}:
            examples.extend({"fixture":label,**vars(a),"verified_original_attributed_miss":known_loss(a)} for a in originals)
    return {"event_selection_options":choices,"incident_verdicts":metrics,"window_outcomes":outcomes,"original_opportunity_examples":examples}
