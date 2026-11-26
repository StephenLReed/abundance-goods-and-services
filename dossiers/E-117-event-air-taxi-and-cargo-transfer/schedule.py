"""Deterministic planning worksheet for one guest wave. Times use half-minute ticks."""

from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Plan:
    key: str
    tails_ready: int
    venue_pads: int
    origin_loading_positions: int
    charge_positions: int
    installed_grid_kw: int
    charger_kw: int
    dwell_min: int = 6
    stage_min: int = 8
    loading_min: int = 4
    one_mov_every_min: float = .5
    restore_whole_turn_kwh: float = 95.49
    instant_refuel_min: int = 0
    individual_single_loaded_turn: bool = False
    park_after_venue: bool = False


def ticks(minutes):
    return ceil(minutes * 2)


class Resources:
    def __init__(self, count, horizon):
        self.use = [bytearray(horizon) for _ in range(count)]

    def free(self, start, stop):
        return next((i for i, calendar in enumerate(self.use) if not any(calendar[start:stop])), None)

    def reserve(self, resource, start, stop):
        self.use[resource][start:stop] = b"\1" * (stop - start)


def movement_free(measurements, ticks_at, separation):
    return all(abs(x - ticks_at) >= separation for x in measurements)


def assign(plan, deadline=180, requests=100):
    """First available flight heuristic. A result demonstrates feasibility for its input proxy."""
    if plan.park_after_venue and (plan.charger_kw or plan.instant_refuel_min):
        raise ValueError("A parked plan needs a separate model for subsequent returns and servicing")
    queue = []
    venue_movements, terminal_movements = [], []
    available = [0] * plan.tails_ready
    horizon = ticks(deadline + 240)
    pads = Resources(plan.venue_pads, horizon)
    loaders = Resources(plan.origin_loading_positions, horizon)
    bays = min(plan.charge_positions, plan.installed_grid_kw // plan.charger_kw) if plan.charger_kw else plan.charge_positions
    energy = Resources(bays, horizon)
    airborne_ticks = ticks(plan.stage_min)
    dwell = ticks(plan.dwell_min)
    prep = ticks(plan.loading_min)
    separation = ticks(plan.one_mov_every_min)
    charge = ticks(
        plan.restore_whole_turn_kwh / plan.charger_kw * 60 if plan.charger_kw else plan.instant_refuel_min
    )
    earliest = airborne_ticks + prep
    for arrival in range(earliest, ticks(deadline) + 1):
        if len(queue) >= requests:
            break
        origin_leave = arrival-airborne_ticks
        venue_leave = arrival+dwell
        origin_return = venue_leave+airborne_ticks
        load_start = origin_leave-prep
        ready_tails = [(ready,idx) for idx,ready in enumerate(available) if ready <= load_start]
        if not ready_tails:
            continue
        move_checks = (
            (venue_movements, arrival), (venue_movements, venue_leave),
            (terminal_movements, origin_leave), (terminal_movements, origin_return),
        )
        if plan.park_after_venue:
            move_checks = ((venue_movements, arrival), (terminal_movements, origin_leave))
        if any(not movement_free(log, time, separation) for log, time in move_checks):
            continue
        if venue_leave-arrival < separation or origin_return-origin_leave < separation:
            continue
        pad = pads.free(arrival, venue_leave)
        loader = loaders.free(load_start, origin_leave)
        if pad is None or loader is None:
            continue
        _, tail = min(ready_tails)
        bay = None
        restore_start = origin_return
        if charge:
            for t in range(origin_return, horizon-charge):
                bay = energy.free(t, t+charge)
                if bay is not None:
                    restore_start = t
                    break
            if bay is None:
                continue
            energy.reserve(bay, restore_start, restore_start+charge)
        restored = restore_start+charge
        available[tail] = horizon if plan.individual_single_loaded_turn or plan.park_after_venue else restored
        pads.reserve(pad, arrival, venue_leave)
        loaders.reserve(loader, load_start, origin_leave)
        venue_movements.append(arrival)
        terminal_movements.append(origin_leave)
        if not plan.park_after_venue:
            venue_movements.append(venue_leave)
            terminal_movements.append(origin_return)
        queue.append({
            "scenario": plan.key, "flight_number": len(queue)+1, "airframe": tail+1, "venue_pad": pad+1,
            "origin_loading_position": loader+1, "origin_charge_or_refuel_bay": "" if bay is None else bay+1,
            "origin_loading_minute":load_start/2,"origin_takeoff_minute":origin_leave/2,
            "venue_touchdown_minute":arrival/2,"venue_pad_clear_minute":venue_leave/2,
            "origin_return_minute":"" if plan.park_after_venue else origin_return/2,
            "restore_start_minute":"" if plan.park_after_venue else restore_start/2,
            "origin_ready_for_next_load_minute":"" if plan.park_after_venue else restored/2,
            "finished_venue_pad_by_minute_120":venue_leave <= 240, "guest_count":4,
        })
    return queue


def cases():
    yield from (
        Plan("reference_300kw_five_pads",43,5,12,16,4800,300),
        Plan("bounded_300kw_with_slack",56,7,16,20,6000,300),
        Plan("faster_charging_but_reduced_origin_grid",56,7,16,20,3000,500),
        Plan("faster_500kw_with_slack",56,7,16,14,7000,500),
        Plan("bounded_300kw_approved_one_minute_airport_spacing",56,7,16,20,6000,300,one_mov_every_min=1),
        Plan("bounded_300kw_close_one_pad_two_chargers",56,6,16,18,5400,300),
        Plan("robust_series_300kw_eleven_pads",56,11,16,20,6000,300),
        Plan("robust_series_one_pad_and_two_bays_lost",56,10,16,18,5400,300),
        Plan("pilot_flown_fuel_supported",38,7,14,10,0,0,instant_refuel_min=6),
        Plan("park_all_visits_at_venue_one_minute_movement_spacing",100,7,18,0,0,0,
             one_mov_every_min=1, individual_single_loaded_turn=True, park_after_venue=True),
        Plan("staged_without_peak_charge",105,7,18,0,0,0,individual_single_loaded_turn=True),
    )


def summary(plan, rows):
    peak_touched = sum(r["venue_touchdown_minute"] <= 120 for r in rows)
    peak_cleared = sum(r["finished_venue_pad_by_minute_120"] for r in rows)
    return {
        "case":plan.key, "ready_tail_count":plan.tails_ready,"venue_pads":plan.venue_pads,"origin_bays":plan.charge_positions,
        "installed_grid_kw_for_chargers":plan.installed_grid_kw,"charger_kw":plan.charger_kw,
        "number_of_energized_charge_bays":min(plan.charge_positions,plan.installed_grid_kw//plan.charger_kw)
        if plan.charger_kw else 0,
        "single_airport_movement_spacing_min":plan.one_mov_every_min,
        "parked_aircraft_at_end_of_arrival_plan":len(rows) if plan.park_after_venue else 0,
        "aircraft_visits_completed_to_180_min":len(rows),"visits_touching_down_in_declared_120min":peak_touched,
        "visits_already_clear_of_pad_by_declared_120min":peak_cleared,
        "guest_peak_gate_and_400_guests":len(rows)>=100 and peak_touched>=80,
        "additional_peak_pad_clearance_margin_pass":len(rows)>=100 and peak_cleared>=80,
        "last_venue_touchdown_minute":rows[-1]["venue_touchdown_minute"] if rows else "",
        "last_return_energy_restore_minute":max((r["origin_ready_for_next_load_minute"] for r in rows if r["origin_return_minute"] != ""), default=""),
    }
