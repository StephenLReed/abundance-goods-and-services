"""Replay the five latest approved report quarters without imputing missing fields."""

from collections import defaultdict
from csv import DictReader
from decimal import Decimal
from pathlib import Path

APPROVED_SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/driverless-ground-transport")


def cpuc():
    totals = defaultdict(lambda: defaultdict(Decimal))
    fields = ("TotalTrips", "TotalVMTPeriod1", "TotalVMTPeriod2", "TotalVMTPeriod3",
              "TotalPassengersCarried", "TotalPMT")
    seen = set()
    for path in sorted(APPROVED_SOURCE.glob("DT06-CPUC-*-monthly.csv")):
        with path.open(encoding="utf-8-sig") as f:
            for row in DictReader(f):
                y, m = int(row["Year"]), int(row["Month"])
                key = (y, m, row["TCPID"])
                if key in seen:
                    raise ValueError("Reported quarter inputs overlap")
                seen.add(key)
                q = (m-1)//3+1
                for field in fields:
                    totals[y,q][field] += Decimal(row[field].replace(",", ""))
    assert len(seen)==15 and len(totals)==5
    for (y,q), r in sorted(totals.items()):
        p1,p2,p3 = (r[f"TotalVMTPeriod{i}"] for i in (1,2,3))
        trips = r["TotalTrips"]
        yield {
            "year":y,"quarter":q,"actual_operator_reported_trips":trips,
            "period_one_available_vehicle_miles":p1, "period_two_enroute_pickup_miles":p2,
            "period_three_passenger_occupied_vehicle_miles":p3,"reported_passenger_person_miles":r["TotalPMT"],
            "occupied_fraction_of_scoped_vehicle_miles":round(p3/(p1+p2+p3),6),
            "occupied_vehicle_miles_per_reported_trip":round(p3/trips,3),
            "passengers_reported_per_trip":round(r["TotalPassengersCarried"]/trips,3),
        }
