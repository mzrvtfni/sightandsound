import json
import csv
import re
# ---------------------------------------------------------------
# Load gender maps
# ---------------------------------------------------------------
def load_gender_map(path):
    m = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            m[row["director"].strip()] = row["gender"].strip().lower()
    return m

gender_2012 = load_gender_map("director_gender_final_2012.csv")
gender_2022 = load_gender_map("director_gender_final.csv")

# ---------------------------------------------------------------
# Load voters CSVs -> name -> id/slug maps
# ---------------------------------------------------------------
def norm_name(s):
    return re.sub(r"\s+", " ", s.strip().lower())
name_to_id_2012 = {}
with open("voters_2012_dl.csv", newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        name_to_id_2012[norm_name(row["voter_name"])] = row["voter_id"].strip()

name_to_slug_2022 = {}
with open("voters_2022_dl.csv", newline="", encoding="utf-8") as f:
    reader = csv.reader(f)
    for row in reader:
        # row[0] = slug, row[1] = voter_name
        slug, voter_name = row[0].strip(), row[1].strip()
        name_to_slug_2022[norm_name(voter_name)] = slug

# ---------------------------------------------------------------
# Load votes CSVs, keyed by voter_id (2012) / voter_slug (2022)
# ---------------------------------------------------------------
def load_votes_2012(path):
    votes_by_voter = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            votes_by_voter.setdefault(row["voter_id"].strip(), []).append(row["film_director"].strip())
    return votes_by_voter

def load_votes_2022(path):
    votes_by_voter = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 8:
                continue
            voter_slug, director = row[0].strip(), row[6].strip()
            votes_by_voter.setdefault(voter_slug, []).append(director)
    return votes_by_voter

votes_by_voter_2012 = load_votes_2012("votes_2012_dl.csv")
votes_by_voter_2022 = load_votes_2022("votes_2022_dl.csv")

# ---------------------------------------------------------------
# Load JSONs
# ---------------------------------------------------------------
with open("2012_b.json", "r") as x:
    old = json.loads(x.read())
with open("2022ab.json", "r") as y:
    new = json.loads(y.read())

old_guys = [d for d in new if any(o["name"] == d["name"] for o in old)]   # returning
new_guys = [d for d in new if not any(o["name"] == d["name"] for o in old)]  # new

# ---------------------------------------------------------------
# % female-directed votes for a list of JSON voter dicts
# ---------------------------------------------------------------
def pct_female_for_group(voter_dicts, year, gender_map, role_filter=None):
    total = 0
    female = 0
    unmatched_voters = 0
    unmatched_directors = set()

    for d in voter_dicts:
        if role_filter == "critic" and d.get("director"):
            continue
        if role_filter == "director" and not d.get("director"):
            continue

        name = norm_name(d["name"])
        if year == 2012:
            voter_id = name_to_id_2012.get(name)
            directors = votes_by_voter_2012.get(voter_id, []) if voter_id else []
        else:
            slug = name_to_slug_2022.get(name)
            directors = votes_by_voter_2022.get(slug, []) if slug else []

        if not directors:
            unmatched_voters += 1
            continue

        for director in directors:
            total += 1
            g = gender_map.get(director, "unknown")
            if g == "female":
                female += 1
            elif g == "unknown":
                unmatched_directors.add(director)

    if unmatched_voters:
        print(f"  [warn] {unmatched_voters} voters had no matching id/slug or no votes found")
    if unmatched_directors:
        print(f"  [warn] {len(unmatched_directors)} distinct directors had no gender match")

    if total == 0:
        return None
    return 100 * female / total

# ---------------------------------------------------------------
# Build the table
# ---------------------------------------------------------------
groups = [
    ("2012 Critics",        old,      2012, gender_2012, "critic"),
    ("2022 Critics",        new,      2022, gender_2022, "critic"),
    ("Returning Critics",   old_guys, 2022, gender_2022, "critic"),
    ("New Critics",         new_guys, 2022, gender_2022, "critic"),
    ("2012 Directors",      old,      2012, gender_2012, "director"),
    ("2022 Directors",      new,      2022, gender_2022, "director"),
    ("Returning Directors", old_guys, 2022, gender_2022, "director"),
    ("New Directors",       new_guys, 2022, gender_2022, "director"),
]

print(f"{'Group':<22} | % votes for female-directed films")
print("-" * 55)
for label, voter_dicts, year, gmap, role in groups:
    print(f"[{label}]")
    pct = pct_female_for_group(voter_dicts, year, gmap, role)
    pct_str = f"{pct:.2f}%" if pct is not None else "n/a (no votes)"
    print(f"{label:<22} | {pct_str}")

def find_unmatched_voters(voter_dicts, year):
    unmatched = []
    for d in voter_dicts:
        name = norm_name(d["name"])
        if year == 2012:
            voter_id = name_to_id_2012.get(name)
            found = voter_id is not None and voter_id in votes_by_voter_2012
        else:
            slug = name_to_slug_2022.get(name)
            found = slug is not None and slug in votes_by_voter_2022
        if not found:
            unmatched.append(d["name"])
    return unmatched

print("2012 unmatched:", find_unmatched_voters(old, 2012))
print("2022 unmatched:", find_unmatched_voters(new, 2022))
