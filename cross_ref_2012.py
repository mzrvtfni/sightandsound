"""
cross_reference_2012.py

Checks how many unique directors in the 2012 ballot data already have a
gender resolved from your 2022 work (director_gender_final.csv). Since the
two years share a lot of the same canonical directors, this should save you
from re-querying Wikidata for most of them.

Usage:
    python cross_reference_2012.py

Inputs:
    votes_2012_dl.csv           (has header row; column: film_director)
    director_gender_final.csv   (your existing 2022 lookup: director, gender, source)

Outputs:
    already_resolved_2012.csv   (director, gender, source)  <- free matches
    new_unresolved_2012.csv     (director)                  <- feed this into
                                                                 the Wikidata script
"""

import csv

VOTES_2012_CSV = "votes_2012_dl.csv"
KNOWN_2022_CSV = "director_gender_final.csv"

OUT_RESOLVED = "already_resolved_2012.csv"
OUT_UNRESOLVED = "new_unresolved_2012.csv"


def load_known(path):
    known = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            known[row["director"].strip()] = (row["gender"].strip(), row["source"].strip())
    return known


def load_unique_2012_directors(path):
    directors = set()
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = row["film_director"].strip()
            if name:
                directors.add(name)
    return sorted(directors)


def main():
    known = load_known(KNOWN_2022_CSV)
    print(f"Loaded {len(known)} known director genders from 2022 work.")

    directors_2012 = load_unique_2012_directors(VOTES_2012_CSV)
    print(f"Found {len(directors_2012)} unique directors in 2012 ballots.")

    resolved = []
    unresolved = []

    for name in directors_2012:
        if name in known:
            gender, source = known[name]
            resolved.append((name, gender, source))
        else:
            unresolved.append(name)

    with open(OUT_RESOLVED, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["director", "gender", "source"])
        for name, gender, source in resolved:
            writer.writerow([name, gender, source])

    with open(OUT_UNRESOLVED, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["director"])
        for name in unresolved:
            writer.writerow([name])

    print(f"\nAlready resolved for free (overlap with 2022): {len(resolved)}")
    print(f"Genuinely new, need lookup: {len(unresolved)}")
    print(f"\nWrote {OUT_RESOLVED} and {OUT_UNRESOLVED}")


if __name__ == "__main__":
    main()
