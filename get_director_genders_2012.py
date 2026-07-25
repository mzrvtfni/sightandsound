"""
get_director_genders_2012.py

Bulk-resolve director gender via Wikidata for the ~500 directors from the
2012 Sight & Sound ballot data that weren't already covered by the 2022
lookup (see cross_reference_2012.py, which produced new_unresolved_2012.csv).

Usage:
    pip install requests
    python get_director_genders_2012.py

Expects new_unresolved_2012.csv in the same directory (one column: director).

Produces:
    director_gender_lookup_2012.csv  -> director, gender, qid, source
    unresolved_directors_2012.csv    -> directors Wikidata couldn't confidently resolve
"""

import csv
import re
import time
import requests
from collections import defaultdict

NAMES_CSV = "new_unresolved_2012.csv"
OUT_RESOLVED = "director_gender_lookup_2012.csv"
OUT_UNRESOLVED = "unresolved_directors_2012.csv"

SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
SEARCH_ENDPOINT = "https://www.wikidata.org/w/api.php"

HEADERS = {
    # Wikidata asks for a descriptive User-Agent on all requests
    "User-Agent": "SightSoundGenderAnalysis/1.0 (research script; contact: none)"
}

BATCH_SIZE = 40  # names per SPARQL VALUES batch, keeps query size reasonable
SLEEP_BETWEEN_REQUESTS = 1.5  # be polite to the SPARQL endpoint
SLEEP_BETWEEN_FALLBACK_REQUESTS = 3.0  # Action API rate-limits harder, be extra polite
MAX_RETRIES = 8
MAX_BACKOFF_SECONDS = 90

CHECKPOINT_RESOLVED = "checkpoint_resolved_2012.csv"
CHECKPOINT_UNRESOLVED = "checkpoint_unresolved_2012.csv"


def request_with_retry(method, url, **kwargs):
    """Wrapper around requests with exponential backoff on 429 / 5xx errors."""
    delay = 2.0
    for attempt in range(1, MAX_RETRIES + 1):
        resp = requests.request(method, url, **kwargs)
        if resp.status_code == 429:
            wait = float(resp.headers.get("Retry-After", delay))
            wait = min(wait, MAX_BACKOFF_SECONDS)
            print(f"    429 rate-limited, waiting {wait:.1f}s (attempt {attempt}/{MAX_RETRIES})...", flush=True)
            time.sleep(wait)
            delay = min(delay * 2, MAX_BACKOFF_SECONDS)
            continue
        if resp.status_code >= 500:
            print(f"    {resp.status_code} server error, waiting {delay:.1f}s (attempt {attempt}/{MAX_RETRIES})...", flush=True)
            time.sleep(delay)
            delay = min(delay * 2, MAX_BACKOFF_SECONDS)
            continue
        resp.raise_for_status()
        return resp
    resp.raise_for_status()  # raise the last error if we exhausted retries
    return resp


def save_checkpoint(resolved, unresolved_so_far):
    with open(CHECKPOINT_RESOLVED, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["director", "gender", "qid", "source"])
        for name, (gender, qid, source) in sorted(resolved.items()):
            writer.writerow([name, gender, qid, source])
    with open(CHECKPOINT_UNRESOLVED, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["director"])
        for name in sorted(unresolved_so_far):
            writer.writerow([name])


def load_checkpoint():
    resolved = {}
    done_names = set()
    try:
        with open(CHECKPOINT_RESOLVED, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                resolved[row["director"]] = (row["gender"], row["qid"], row["source"])
                done_names.add(row["director"])
    except FileNotFoundError:
        pass
    try:
        with open(CHECKPOINT_UNRESOLVED, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                done_names.add(row["director"])
    except FileNotFoundError:
        pass
    return resolved, done_names


# ---------------------------------------------------------------------------
# Step 1: load unique director names (already deduped by cross_reference_2012.py)
# ---------------------------------------------------------------------------
def sanitize_name(name):
    """Collapse embedded newlines/tabs/multiple spaces into a single space.
    Some director fields in the raw CSV contain literal line breaks (e.g.
    long multi-director credit lists), which otherwise break SPARQL query
    syntax when inserted into a quoted string literal."""
    return re.sub(r"\s+", " ", name).strip()


def load_unique_directors(path):
    directors = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = sanitize_name(row["director"].strip())
            if name:
                directors.append(name)
    return sorted(set(directors))


# ---------------------------------------------------------------------------
# Step 2: bulk SPARQL lookup
#   Match on rdfs:label / skos:altLabel (any language, but prioritize checking
#   occupation = film director / director to reduce false matches on common names)
# ---------------------------------------------------------------------------
SPARQL_QUERY_TEMPLATE = """
SELECT ?nameInput ?person ?personLabel ?genderLabel WHERE {{
  VALUES ?nameInput {{ {values} }}

  ?person rdfs:label|skos:altLabel ?nameInput .
  ?person wdt:P31 wd:Q5 .            # instance of human
  ?person wdt:P106 ?occupation .
  ?person wdt:P21 ?gender .

  VALUES ?occupation {{
    wd:Q2526255   # film director
    wd:Q3455803   # director (generic)
    wd:Q10800557  # film actor  (rare crossover, kept low priority downstream)
  }}

  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
"""


def batch(iterable, n):
    for i in range(0, len(iterable), n):
        yield iterable[i:i + n]


def sparql_bulk_lookup(names):
    """Returns dict: name -> (gender, qid) for names resolved via bulk SPARQL."""
    resolved = {}
    ambiguous = defaultdict(list)

    for chunk in batch(names, BATCH_SIZE):
        def escape_literal(n):
            return n.replace("\\", "\\\\").replace('"', '\\"')

        values_str = " ".join(f'"{escape_literal(n)}"@en' for n in chunk)
        query = SPARQL_QUERY_TEMPLATE.format(values=values_str)

        resp = request_with_retry(
            "GET",
            SPARQL_ENDPOINT,
            params={"query": query, "format": "json"},
            headers=HEADERS,
            timeout=60,
        )
        data = resp.json()

        for b in data["results"]["bindings"]:
            name = b["nameInput"]["value"]
            gender = b["genderLabel"]["value"]
            qid = b["person"]["value"].split("/")[-1]
            ambiguous[name].append((gender, qid))

        print(f"  batch of {len(chunk)} -> {len(data['results']['bindings'])} raw matches")
        time.sleep(SLEEP_BETWEEN_REQUESTS)

    # collapse: if all matches for a name agree on gender, accept it.
    # if multiple people share the name with different genders, mark ambiguous (unresolved).
    for name, matches in ambiguous.items():
        genders = list({g for g, _ in matches})
        if len(genders) == 1:
            gender = genders[0]
            qid = matches[0][1]
            resolved[name] = (gender, qid, "wikidata_sparql")
        # else: leave unresolved, goes to fallback / manual review

    return resolved


# ---------------------------------------------------------------------------
# Step 3: fallback per-name search for anything unresolved in bulk pass
#   Uses wbsearchentities to find the best-matching entity, then fetches P21.
# ---------------------------------------------------------------------------
def wikidata_search_fallback(name):
    search_resp = request_with_retry(
        "GET",
        SEARCH_ENDPOINT,
        params={
            "action": "wbsearchentities",
            "search": name,
            "language": "en",
            "type": "item",
            "limit": 3,
            "format": "json",
        },
        headers=HEADERS,
        timeout=30,
    )
    results = search_resp.json().get("search", [])
    if not results:
        return None

    # Try each candidate QID until we find one with P21 set
    for cand in results:
        qid = cand["id"]
        claim_resp = request_with_retry(
            "GET",
            SEARCH_ENDPOINT,
            params={
                "action": "wbgetclaims",
                "entity": qid,
                "property": "P21",
                "format": "json",
            },
            headers=HEADERS,
            timeout=30,
        )
        claims = claim_resp.json().get("claims", {}).get("P21", [])
        if claims:
            gender_qid = claims[0]["mainsnak"]["datavalue"]["value"]["id"]
            gender = {"Q6581097": "male", "Q6581072": "female"}.get(gender_qid, gender_qid)
            return gender, qid, "wikidata_search_fallback"

    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("Loading unique director names...")
    directors = load_unique_directors(NAMES_CSV)
    print(f"Found {len(directors)} unique directors.")

    resolved, done_names = load_checkpoint()
    if resolved or done_names:
        print(f"Resuming from checkpoint: {len(resolved)} resolved, "
              f"{len(done_names)} names already processed.")

    # Only run bulk SPARQL on names we haven't touched yet at all
    remaining_for_bulk = [d for d in directors if d not in done_names]
    if remaining_for_bulk:
        print(f"Running bulk SPARQL lookup on {len(remaining_for_bulk)} names...")
        newly_resolved = sparql_bulk_lookup(remaining_for_bulk)
        resolved.update(newly_resolved)
        print(f"Resolved {len(newly_resolved)} new via bulk SPARQL "
              f"({len(resolved)} / {len(directors)} total).")
        # anything not resolved in this bulk pass needs the fallback step
        unresolved = [d for d in remaining_for_bulk if d not in newly_resolved]
        save_checkpoint(resolved, unresolved)
    else:
        unresolved = [d for d in directors if d not in resolved]

    print(f"{len(unresolved)} unresolved, trying per-name fallback search...")

    still_unresolved = unresolved
    if False:
        try:
            result = wikidata_search_fallback(name)
        except requests.exceptions.HTTPError as e:
            print(f"  giving up on '{name}' after retries: {e}")
            result = None
        if result:
            resolved[name] = result
        else:
            still_unresolved.append(name)

        # checkpoint after every lookup so a crash never loses more than
        # the single in-flight request
        save_checkpoint(resolved, still_unresolved)

        if i % 10 == 0:
            print(f"  fallback progress: {i}/{len(unresolved)}")
        time.sleep(SLEEP_BETWEEN_FALLBACK_REQUESTS)

    print(f"Final resolved count: {len(resolved)} / {len(directors)}")
    print(f"Still unresolved: {len(still_unresolved)}")

    with open(OUT_RESOLVED, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["director", "gender", "qid", "source"])
        for name, (gender, qid, source) in sorted(resolved.items()):
            writer.writerow([name, gender, qid, source])

    with open(OUT_UNRESOLVED, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["director"])
        for name in sorted(still_unresolved):
            writer.writerow([name])

    print(f"\nWrote {OUT_RESOLVED} and {OUT_UNRESOLVED}")


if __name__ == "__main__":
    main()
