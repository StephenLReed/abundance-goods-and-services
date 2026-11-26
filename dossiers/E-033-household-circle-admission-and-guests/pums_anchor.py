"""Tabulate weights for occupied homes with two or more usual adults in ACS PUMS.

Pass the official 2024 1-Year CSV person and housing archives. This script emits
only aggregate estimates and never copies household identifiers into outputs.
"""

from collections import Counter
import csv
import io
from math import sqrt
from pathlib import Path
import sys
from zipfile import ZipFile


def archive_csv(archive):
    with ZipFile(archive) as z:
        for name in z.namelist():
            if Path(name).name.startswith("psam_") and name.endswith(".csv"):
                with z.open(name) as raw, io.TextIOWrapper(raw, encoding="ascii") as stream:
                    iterator = csv.reader(stream)
                    yield next(iterator), iterator


def tabulate(people, housing):
    adults = Counter()
    for header, records in archive_csv(people):
        serial, age = (header.index(c) for c in ("SERIALNO", "AGEP"))
        for record in records:
            if int(record[age]) >= 18:
                adults[record[serial]] += 1

    n = [0]*81
    d = [0]*81
    multi_sample = all_sample = three_weight = 0
    for header, records in archive_csv(housing):
        serial, occupied, form = (header.index(c) for c in ("SERIALNO", "NP", "TYPEHUGQ"))
        weights = [header.index("WGTP" + suffix) for suffix in ["", *map(str,range(1,81))]]
        for record in records:
            if record[form] != "1" or not int(record[occupied] or 0):
                continue
            adult_count = adults[record[serial]]
            all_sample += 1
            if adult_count >= 2:
                multi_sample += 1
            if adult_count >= 3:
                three_weight += int(record[weights[0]])
            for i, index in enumerate(weights):
                w = int(record[index])
                d[i] += w
                if adult_count >= 2:
                    n[i] += w

    share=n[0]/d[0]
    se = sqrt(4/80 * sum((n[i]/d[i]-share)**2 for i in range(1,81)))
    return {"occupied_homes_sample":all_sample,"at_least_two_adult_sample":multi_sample,
            "occupied_homes_weighted":d[0],"at_least_two_adult_weighted":n[0],
            "at_least_three_adult_weighted":three_weight,"share_2_plus_adults":round(share,9),
            "share_90pct_pums_replicate_moe":round(1.645*se,9)}


def main():
    summary=tabulate(*sys.argv[1:])
    writer=csv.DictWriter(sys.stdout,fieldnames=summary,lineterminator="\n")
    writer.writeheader()
    writer.writerow(summary)


if __name__=="__main__":
    main()
