"""Replay concurrent no-charge access, paid delivery and funding across the household frame."""

from csv import DictReader
from math import ceil
from pathlib import Path
import sys

from acceptance import CATEGORIES, Probe, Region, Retention, qualifies

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import replay_annual_service_offers, write_rows

RAMP = (.014, .033, .076, .143, .25, .41, .60, .81, 1, 1.07)


def load(name):
    with (HERE / name).open(newline="") as stream:
        return [{k: v if k in {"case", "geography", "offer", "target_column"} else float(v) for k, v in row.items()}
                for row in DictReader(stream)]


def reach(cases, regions):
    total = sum(r["households"] for r in regions)
    for p in cases:
        case = p["case"]
        proof_regions = []
        for row in regions:
            lower = max(0, row[case] - row["high_reach_error_points"])
            proof_regions.append(Region(row["geography"], int(row["households"]), lower))
        national = sum(r[case] * r["households"] for r in regions) / total
        # Illustrative national lower bound; estimate from linked survey weights in service.
        lower = max(0, national - .017)
        probes = [Probe(stratum, cat, 100, int(p["local_probe_success"]), True)
                  for stratum in ("metro", "rural_low_connectivity") for cat in sorted(CATEGORIES)]
        qualified = qualifies(proof_regions, probes, lower,
                              linked_original_household_panel_and_no_mandatory_charges=True)
        universal = qualifies(proof_regions, probes, lower, universal=True, funded_universal=bool(p["universal_eligibility"]),
                              linked_original_household_panel_and_no_mandatory_charges=True)
        learning = Retention(True, .21, .05, p["machine_transfer_lower"]).qualifies()
        yield dict(case=case, total_original_households=int(total), linked_households=round(total * national),
                   national_joint_point=round(national, 6), national_joint_lower=round(lower, 6),
                   minimum_division_lower=round(min(r.verified_joint_reach_lower for r in proof_regions if r.geography != "territories"), 6),
                   qualification=qualified, universal=universal, qualified_and_room_playback=qualified and p["room_display_share"] == 1,
                   qualified_and_unified_controller=qualified and bool(p["one_controller"]),
                   qualified_and_retained_tutoring=qualified and learning)


def program(cases, regions, staffed_delay=False, demand_scale=1, funding_cap_2036=None):
    for p, target in zip(cases, reach(cases, regions)):
        prior_items = prior_devices = prior_premium = 0
        prior_homes = 0
        cumulative = discounted = 0
        for year, ramp in enumerate(RAMP, 2028):
            homes = min(target["total_original_households"], round(target["linked_households"] * ramp))
            gear = round(4 * p["gear_exercise"] * homes * demand_scale)
            media = round(24 * p["media_exercise"] * homes * demand_scale)
            tutoring = round(24 * p["tutoring_exercise"] * homes * demand_scale)
            usable_item_annual_turns = 365 / 4 * .75
            items = ceil(gear / usable_item_annual_turns * p["stock_geography_multiplier"])
            devices = round(homes * p["covered_device_gap"])
            premium = round(homes * p["room_display_share"] * p["room_new_install_fraction"])
            automated_physical = p["case"] == "high" and year >= 2034 + 3 * staffed_delay
            human_fraction = p["human_fraction"]
            gear_cost = gear * (p["gear_cost"] + (3.20 if p["case"] == "high" and not automated_physical else 0))
            media_cost = media * p["media_cost"]
            tutor_cost = tutoring * (human_fraction * 10 + (1 - human_fraction) * p["machine_tutor_cost"])
            support = homes * p["site_support_per_household"]
            connectivity = devices * 54
            stock_capex = max(0, items - round(.88 * prior_items)) * 152
            devices_capex = max(0, devices - round(.85 * prior_devices)) * p["basic_device_capex"]
            program_capex = max(0, homes - prior_homes) * 3.8
            room_increment = max(0, premium - round(.90 * prior_premium)) * 680 + 32 * premium
            base_cost = gear_cost + media_cost + tutor_cost + support + connectivity + stock_capex + devices_capex + program_capex
            receipts = base_cost * p["commit_fraction"]
            if funding_cap_2036 is not None:
                receipts = min(receipts, ramp * funding_cap_2036)
            difference = receipts - base_cost
            cumulative += difference
            discounted += difference / 1.035 ** (year - 2027)
            prior_items, prior_devices, prior_premium, prior_homes = items, devices, premium, homes
            yield dict(case=p["case"], year=year, staffed_delay=staffed_delay, co_covered_households=homes, demand_scale=demand_scale,
                       completed_gear_loans=gear, media_starts=media, tutoring_sessions=tutoring,
                       direct_human_tutor_fte=round(tutoring * human_fraction / (3 * 1400)),
                       gear_serviceable_stock=items, lending_operations=round(gear_cost), content_license_and_plays=round(media_cost),
                       tutoring_direct=round(tutor_cost), ongoing_local_support=round(support), connectivity=round(connectivity),
                       lending_stock_capex=round(stock_capex), receiver_capex=round(devices_capex), launch_and_integration_capex=round(program_capex),
                       modeled_public_and_other_funding=round(receipts), federal_appropriation_hypothesis=round(.58 * receipts),
                       state_local_hypothesis=round(.31 * receipts), philanthropy_and_contract_hypothesis=round(.11 * receipts),
                       household_fees=0, core_cost=round(base_cost),
                       cost_per_covered_household=round(base_cost / homes, 2), separate_room_increment=round(room_increment),
                       separate_full_pool_paid_alternative_gross_at_10_mo=homes * 120,
                       unfunded_core=round(-difference), cumulative_unfunded_core=round(-cumulative),
                       discounted_core_funding_shortfall=round(-discounted))


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "projections"
    regions, cases = load("regions.csv"), load("cases.csv")
    write_rows(out / "qualification.csv", list(reach(cases, regions)))
    write_rows(out / "annual_program.csv", list(program(cases, regions)) + list(program(cases, regions, staffed_delay=True)))
    stressed = program([cases[-1]], regions, staffed_delay=True, demand_scale=1.5, funding_cap_2036=4_000_000_000)
    write_rows(out / "high_funding_stress.csv", list(stressed))
    replay_annual_service_offers(load("offers.csv"), load("vendor_cases.csv"), out)
