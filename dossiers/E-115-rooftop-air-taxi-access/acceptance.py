"""Reproduce the E-115 primary and scheduled scope with original request clocks."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date

START, END = date(2036, 1, 1), date(2036, 12, 31)
CLASSES = ("residence", "business")


@dataclass(frozen=True)
class Site:
    code: str
    market: str
    occupied_premises: str
    roof_on_occupied_building: bool
    domestic: bool
    verified_ordinary_operators: frozenset[str]


@dataclass(frozen=True)
class Pickup:
    original_id: str
    site: str
    day: date
    operator: str
    passenger_pickup_completed: bool
    actual_authorized_original_scope: bool


@dataclass(frozen=True)
class Request:
    original_id: str
    site: str
    day: date
    original_eligible: bool
    operator: str
    ready_minute: float
    touchdown_minute: float | None
    safe_boarding_clearance_minute: float | None
    actual_authorized_original_scope: bool
    scheduled_minute: float | None = None
    staged_for_known_pending_request: bool = False


def check_unique(rows, field):
    values = [getattr(row, field) for row in rows]
    if len(set(values)) != len(values):
        raise ValueError(f"Original {field} duplicated")


def request_success(request):
    touch = request.touchdown_minute
    clear = request.safe_boarding_clearance_minute
    if not request.actual_authorized_original_scope or touch is None or clear is None or clear < touch:
        return False
    if request.scheduled_minute is None:
        return (not request.staged_for_known_pending_request
                and request.ready_minute <= touch <= clear <= request.ready_minute + 5)
    low = request.scheduled_minute - 2.5
    high = request.scheduled_minute + 2.5
    return request.ready_minute <= low <= touch <= clear <= high


def scope(sites, pickups):
    allowed = {
        site.code: site for site in sites
        if site.market and site.occupied_premises in CLASSES and site.roof_on_occupied_building and site.domestic
        and site.verified_ordinary_operators
    }
    months = defaultdict(set)
    original = Counter()
    for row in pickups:
        site = allowed.get(row.site)
        if (site and START <= row.day <= END and row.operator in site.verified_ordinary_operators
                and row.passenger_pickup_completed and row.actual_authorized_original_scope):
            months[row.site].add(row.day.month)
            original[row.site] += 1
    active = {code: site for code, site in allowed.items() if len(months[code]) >= 2}
    group_sites = Counter((site.market, site.occupied_premises) for site in active.values())
    markets = {site.market for site in active.values()}
    cross_class_markets = {m for m in markets if all(group_sites[m, c] for c in CLASSES)}
    by_class = {c: sum(value for (_, p), value in group_sites.items() if p == c) for c in CLASSES}
    recurring = len(cross_class_markets) >= 2 and min(by_class.values()) >= 10
    completions = sum(original[code] for code in active)
    return allowed, active, group_sites, by_class, recurring, completions, original


def evaluate_requests(rows, active_sites):
    observed = Counter()
    on_time = Counter()
    for r in rows:
        site = active_sites.get(r.site)
        if not (site and r.original_eligible and START <= r.day <= END and r.operator in site.verified_ordinary_operators):
            continue
        # Occupied, weather, closure, abandoned and false clearance all remain in the request denominator.
        if r.scheduled_minute is not None and r.ready_minute > r.scheduled_minute - 2.5:
            continue
        timing = "on_demand" if r.scheduled_minute is None else "scheduled"
        key = (timing, site.market, site.occupied_premises)
        observed[key] += 1
        on_time[key] += request_success(r)
    return observed, on_time


def market_class_rows(active_sites, observed, on_time):
    groups = sorted({(site.market, site.occupied_premises) for site in active_sites.values()})
    for timing in ("on_demand", "scheduled"):
        for market, premise in groups:
            k = (timing, market, premise)
            yield {
                "timing": timing, "market": market, "premise_class": premise,
                "eligible": observed[k], "cleared_on_time": on_time[k],
                "case_strict_minimum_observed": observed[k] >= 10 and 5 * on_time[k] >= 4 * observed[k],
            }


def score(sites, pickups, requests, *, audited_on_demand=False, audited_schedule=False):
    for rows, field in ((sites, "code"), (pickups, "original_id"), (requests, "original_id")):
        check_unique(rows, field)
    allowed, active, group_sites, classes, valid_sites, completions, original = scope(sites, pickups)
    valid_operation = valid_sites and completions >= 200
    observed, on_time = evaluate_requests(requests, active)
    out = {
        "qualifying_residence_sites": classes["residence"], "qualifying_business_sites": classes["business"],
        "qualifying_pickups": completions, "recurring_roof_coverage_and_200_pickups": valid_operation,
        "one_bespoke_residence_with_20_pickups": any(
            allowed[site].occupied_premises == "residence" and n >= 20 for site, n in original.items()
        ),
    }
    for timing, audit in (("on_demand", audited_on_demand), ("scheduled", audited_schedule)):
        groups = [(timing, market, site_class) for market, site_class in group_sites]
        total = sum(observed[group] for group in groups)
        passes = sum(on_time[group] for group in groups)
        base = audit and valid_operation and total >= 100 and 5 * passes >= 4 * total
        out.update({
            f"{timing}_original_eligible_requests": total,
            f"{timing}_cleared_on_time": passes,
            f"{timing}_primary_pooled": base,
            f"{timing}_each_market_site_class_strict": base and all(
                observed[group] >= 10 and 5 * on_time[group] >= 4 * observed[group] for group in groups
            ),
        })
    return out


def example_inputs():
    sites = tuple(
        Site(str(i), "north" if i // 10 == 0 else "south", CLASSES[i % 2], True, True, frozenset({"operator"}))
        for i in range(20)
    )
    pickups = tuple(
        Pickup(f"pickup-{i}-{n}", str(i), date(2036, 5 + n % 2, 4), "operator", True, True)
        for i in range(20) for n in range(10)
    )
    request = tuple(
        Request(
            f"request-{i}-{n}", str(i), date(2036, 5, 5), True, "operator", 10,
            14 if n < 4 else None, 15 if n < 4 else None, n < 4
        )
        for i in range(20) for n in range(5)
    )
    scheduled = tuple(replace(r, original_id=f"scheduled-{r.original_id}", scheduled_minute=13) for r in request)

    return sites, pickups, request, scheduled


def examples():
    sites, pickups, request, scheduled = example_inputs()

    def eligible(s=sites, p=pickups, r=request, **kwargs):
        return score(s, p, r, audited_on_demand=kwargs.get("demand", True), audited_schedule=kwargs.get("scheduled", True))

    return {
        "inclusive_five_minute_80_percent_pooled_and_each_group": eligible(),
        "one_weather_or_no_service_failure_below_80": eligible(r=(replace(request[0], touchdown_minute=None), *request[1:])),
        "one_request_served_via_staging_after_pending_signal": eligible(
            r=(replace(request[0], staged_for_known_pending_request=True), *request[1:])
        ),
        "arrival_before_customer_readiness_overrides_nominal_clock": eligible(
            r=(replace(request[0], touchdown_minute=9.99), *request[1:])
        ),
        "touchdown_with_clearance_after_five_is_late": eligible(
            r=(replace(request[0], safe_boarding_clearance_minute=15.01), *request[1:])
        ),
        "100_requests_without_independent_consecutive_audit": eligible(demand=False),
        "only_99_original_requests": eligible(r=request[:-1]),
        "one_pickup_use_month_on_first_site": eligible(p=tuple(
            replace(r, day=date(2036, 5, 4)) if r.site=="0" else r for r in pickups
        )),
        "actual_pad_at_ground_level_ineligible": eligible(s=(replace(sites[0], roof_on_occupied_building=False), *sites[1:])),
        "one_cross_class_market_only": eligible(s=tuple(
            replace(s, market="north") if s.occupied_premises=="residence" else s for s in sites
        )),
        "199_completed_pickups": eligible(p=pickups[:-1]),
        "pooled_pass_subgroup_fail": eligible(r=tuple(
            replace(r, touchdown_minute=None, safe_boarding_clearance_minute=None, actual_authorized_original_scope=False)
            if r.original_id == "request-0-0" else replace(
                r, touchdown_minute=14, safe_boarding_clearance_minute=15, actual_authorized_original_scope=True
            ) if r.original_id == "request-1-4" else r for r in request
        )),
        "booked_only_with_centered_window": eligible(r=scheduled),
        "booked_boarding_after_centered_window": eligible(
            r=(replace(scheduled[0], safe_boarding_clearance_minute=15.501), *scheduled[1:])
        ),
        "booked_traveler_not_available_at_window_start": eligible(r=(replace(scheduled[0], ready_minute=11), *scheduled[1:])),
    }


@dataclass(frozen=True)
class MatchedJourney:
    original_id: str
    original_occupied_address: str
    premises_class: str
    market: str
    approved_site_id: str
    day: date
    access_type: str
    ordinary_authorized_completed: bool
    on_customer_property: bool
    original_door_to_pad_min: float
    original_pad_to_safe_clearance_min: float


def alternative_access(rows):
    """Compare equal origin cohorts. Shared terminal ID can repeat across origins."""
    check_unique(rows, "original_id")
    results = {}
    for mode in ("on_property_grade", "shared_terminal"):
        qualifying = [
            row for row in rows
            if row.access_type == mode and row.ordinary_authorized_completed
            and START <= row.day <= END and row.market and row.premises_class in CLASSES
            and row.approved_site_id and row.original_occupied_address and row.original_door_to_pad_min >= 0
            and row.original_pad_to_safe_clearance_min >= 0
            and (mode != "on_property_grade" or row.on_customer_property)
        ]
        residences_and_businesses = {c: {r.original_occupied_address for r in qualifying if r.premises_class == c}
                                      for c in CLASSES}
        groups = {(r.market, r.premises_class) for r in qualifying}
        cross_class_markets = sum(all((market, c) in groups for c in CLASSES)
                                  for market in {r.market for r in qualifying})
        results[mode] = {
            "eligible_completed_pickups": len(qualifying),
            "independent_cross_class_markets": cross_class_markets,
            "residence_addresses": len(residences_and_businesses["residence"]),
            "business_addresses": len(residences_and_businesses["business"]),
            "different_approved_landing_sites": len({r.approved_site_id for r in qualifying}),
            "matching_scope_alternative": len(qualifying) >= 200 and cross_class_markets >= 2
            and all(len(residences_and_businesses[c]) >= 10 for c in CLASSES),
        }
    return results


def alternate_examples():
    rows = tuple(
        MatchedJourney(
            f"{i}_{j}", f"address-{i}", CLASSES[i%2], f"market-{i//10}", f"shared-{i//10}", START,
            "shared_terminal", True, False, 15, 4
        ) for i in range(20) for j in range(10)
    )
    at_grade = tuple(replace(r, access_type="on_property_grade", on_customer_property=True,
                             approved_site_id=r.original_occupied_address, original_door_to_pad_min=4) for r in rows)
    wrong_footprint = tuple(replace(r, on_customer_property=False) if r.original_occupied_address=="address-1" else r
                            for r in at_grade)
    return {
        "shared_serves_20_addresses_using_two_sites": alternative_access(rows)["shared_terminal"],
        "on_property_serves_20_addresses_using_20_sites": alternative_access(at_grade)["on_property_grade"],
        "off_property_site_excluded_from_grade_scope": alternative_access(wrong_footprint)["on_property_grade"],
        "prebooked_shared_only_199_completed": alternative_access(rows[:-1])["shared_terminal"],
    }
