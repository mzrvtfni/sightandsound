"""
top_share_analysis.py

Simple version: for critics and directors separately, and for male vs female
directed films separately, show:
  - total votes in that pool
  - the top N films/directors by vote count
  - what % of that pool's total votes the top 5 / top 10 / top 20 films account for

Usage:
    python top_share_analysis.py

Inputs (same directory):
    votes_2022_dl.csv          (voter_slug, role, ballot_len, title, title_slug,
                                 year, director, director_slug)
    director_gender_final.csv  (director, gender, source)

Output:
    Prints tables to console
    Writes top_share_report.txt with the same info
"""

import csv
from collections import Counter, defaultdict
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
VOTES_CSV = "votes_2022_dl.csv"
GENDER_CSV = "director_gender_final.csv"
OUT_REPORT = "top_share_report.txt"

TOP_NS = [5, 10, 20]


def load_gender_map(path):
    m = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            m[row["director"].strip()] = row["gender"].strip().lower()
    return m


def load_votes(path, gender_map):
    votes = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 8:
                continue
            voter, role, ballot_len, title, title_slug, year, director, director_slug = row[:8]
            gender = gender_map.get(director.strip(), "unknown")
            votes.append({
                "voter": voter.strip(),
                "role": role.strip().lower(),   # e.g. "film critic" or "director"
                "title": title.strip(),
                "title_key": (title_slug.strip(), year.strip()),
                "director": director.strip(),
                "gender": gender,
            })
    return votes


def normalize_role(role):
    """Collapse role strings down to 'critic' or 'director'."""
    role_l = role.lower()
    if "direct" in role_l:
        return "director"
    return "critic"   # covers "Film Critic", "Critic", "Programmer", etc. -- adjust if needed


def top_share_table(votes_subset, label, out_lines):
    film_votes = Counter(v["title_key"] for v in votes_subset)
    film_title = {v["title_key"]: v["title"] for v in votes_subset}
    film_director = {v["title_key"]: v["director"] for v in votes_subset}

    total = sum(film_votes.values())
    ranked = film_votes.most_common()
    n_unique = len(ranked)

    header = f"\n=== {label} ==="
    print(header)
    out_lines.append(header)

    line = f"Total votes in this pool: {total}  |  Unique films: {n_unique}"
    print(line)
    out_lines.append(line)

    if total == 0:
        return

    avg_votes_per_film = total / n_unique
    line = f"Average votes PER FILM in this pool: {avg_votes_per_film:.2f}"
    print(line)
    out_lines.append(line)

    for n in TOP_NS:
        top_n_votes = sum(c for _, c in ranked[:n])
        pct = 100 * top_n_votes / total
        line = f"Top {n:>2} films account for {pct:5.1f}% of this pool's votes"
        print(line)
        out_lines.append(line)

    line = "\nTop films in this pool:"
    print(line)
    out_lines.append(line)
    for i, (key, count) in enumerate(ranked[:15], 1):
        pct = 100 * count / total
        title = film_title[key]
        director = film_director[key]
        line = f"  {i:>2}. {title} ({director}) - {count} votes ({pct:.1f}%)"
        print(line)
        out_lines.append(line)


def avg_picks_per_voter(role_votes, role_voters, out_lines):
    """
    role_voters = full set of voter slugs in this role (so voters with ZERO
    female picks are counted in the denominator, not just voters who had >=1).
    """
    female_picks_per_voter = Counter()
    male_picks_per_voter = Counter()
    for v in role_votes:
        if v["gender"] == "female":
            female_picks_per_voter[v["voter"]] += 1
        elif v["gender"] == "male":
            male_picks_per_voter[v["voter"]] += 1

    n_voters = len(role_voters)
    total_female_picks = sum(female_picks_per_voter.values())
    total_male_picks = sum(male_picks_per_voter.values())

    avg_female = total_female_picks / n_voters if n_voters else 0
    avg_male = total_male_picks / n_voters if n_voters else 0
    n_voters_with_female_pick = sum(1 for v in role_voters if female_picks_per_voter.get(v, 0) > 0)

    lines = [
        f"\nAverage female-directed picks per voter (out of ~10-ballot, "
        f"{n_voters} voters total): {avg_female:.3f}",
        f"Average male-directed picks per voter: {avg_male:.3f}",
        f"Voters with >=1 female-directed pick: {n_voters_with_female_pick} "
        f"({100 * n_voters_with_female_pick / n_voters:.1f}% of voters)"
        if n_voters else "",
    ]
    for line in lines:
        print(line)
        out_lines.append(line)


def token_voter_analysis(role_votes, label, out_lines):
    """
    Among voters who included EXACTLY ONE female-directed film in their ballot,
    which films are those, and what % share does each get within this
    "single token pick" subset?
    """
    female_picks_by_voter = defaultdict(list)
    for v in role_votes:
        if v["gender"] == "female":
            female_picks_by_voter[v["voter"]].append(v)

    token_voters = [voter for voter, picks in female_picks_by_voter.items() if len(picks) == 1]
    token_votes = [female_picks_by_voter[voter][0] for voter in token_voters]

    film_counts = Counter(v["title_key"] for v in token_votes)
    film_title = {v["title_key"]: v["title"] for v in token_votes}
    film_director = {v["title_key"]: v["director"] for v in token_votes}

    total = len(token_votes)
    ranked = film_counts.most_common()

    header = f"\n=== {label}: TOKEN VOTERS (exactly 1 female-directed pick) ==="
    print(header)
    out_lines.append(header)

    line = f"Number of voters with exactly 1 female-directed pick: {total}"
    print(line)
    out_lines.append(line)

    if total == 0:
        return []

    line = f"Unique films among these single picks: {len(ranked)}"
    print(line)
    out_lines.append(line)

    for n in TOP_NS:
        top_n = sum(c for _, c in ranked[:n])
        pct = 100 * top_n / total
        line = f"Top {n:>2} films account for {pct:5.1f}% of all 'token' picks"
        print(line)
        out_lines.append(line)

    line = "\nTop films among 'token' single picks:"
    print(line)
    out_lines.append(line)
    for i, (key, count) in enumerate(ranked[:20], 1):
        pct = 100 * count / total
        title = film_title[key]
        director = film_director[key]
        line = f"  {i:>2}. {title} ({director}) - {count} voters ({pct:.1f}%)"
        print(line)
        out_lines.append(line)

    return token_votes


def lorenz_curve_data(film_votes_counter):
    counts = sorted(film_votes_counter.values(), reverse=True)
    total = sum(counts)
    n = len(counts)
    cum_votes = np.cumsum(counts) / total * 100
    cum_films = np.arange(1, n + 1) / n * 100
    return cum_films, cum_votes


def plot_lorenz_by_role(role, male_votes, female_votes, token_votes):
    male_counts = Counter(v["title_key"] for v in male_votes)
    female_counts = Counter(v["title_key"] for v in female_votes)
    token_counts = Counter(v["title_key"] for v in token_votes)

    cf_m, cv_m = lorenz_curve_data(male_counts)
    cf_f, cv_f = lorenz_curve_data(female_counts)

    plt.figure(figsize=(7, 7))
    plt.plot(cf_m, cv_m, label="Male-directed films", linewidth=2)
    plt.plot(cf_f, cv_f, label="Female-directed films", linewidth=2)

    if token_counts:
        cf_t, cv_t = lorenz_curve_data(token_counts)
        plt.plot(cf_t, cv_t, label="Female-directed, 'token' single picks only",
                  linewidth=2, linestyle="--")

    plt.plot([0, 100], [0, 100], linestyle=":", color="gray", label="Perfect equality")
    plt.xlabel("Cumulative % of films (ranked most- to least-voted)")
    plt.ylabel("Cumulative % of votes")
    plt.title(f"Vote concentration: {role} voters (full range, % normalized)")
    plt.legend()
    plt.tight_layout()
    out_path = f"lorenz_curve_{role.lower()}.png"
    plt.savefig(out_path, dpi=150)
    plt.close()
    print(f"Saved {out_path}")

    # ------------------------------------------------------------------
    # Zoomed, rank-based version: pool sizes differ a lot (e.g. 3198 vs
    # 546 unique films), so normalizing both to 0-100% on the x-axis
    # squashes the top-N divergence into an invisible sliver near the
    # origin. Plotting by RAW rank (not %) for the top ~50 films makes
    # the actual top-N% story (already computed numerically above)
    # visible.
    # ------------------------------------------------------------------
    top_n_zoom = 50

    def cum_share_by_rank(counter, n):
        counts = sorted(counter.values(), reverse=True)[:n]
        total = sum(counter.values())
        cum = np.cumsum(counts) / total * 100
        ranks = np.arange(1, len(cum) + 1)
        return ranks, cum

    ranks_m, cum_m = cum_share_by_rank(male_counts, top_n_zoom)
    ranks_f, cum_f = cum_share_by_rank(female_counts, top_n_zoom)

    plt.figure(figsize=(8, 6))
    plt.plot(ranks_m, cum_m, label="Male-directed films", linewidth=2, marker="o", markersize=3)
    plt.plot(ranks_f, cum_f, label="Female-directed films", linewidth=2, marker="o", markersize=3)

    if token_counts:
        ranks_t, cum_t = cum_share_by_rank(token_counts, min(top_n_zoom, len(token_counts)))
        plt.plot(ranks_t, cum_t, label="Female-directed, 'token' single picks only",
                 linewidth=2, linestyle="--", marker="o", markersize=3)
    df = pd.DataFrame({
        "Rank": ranks_m,
        "Male-directed films": cum_m,
        "Female-directed films": cum_f
    })

    if token_counts:
        df["Female-directed token picks"] = pd.Series(cum_t)

    df.to_csv(
        f"rank_concentration_2022_{role.lower()}.csv",
        index=False
    )
    plt.xlabel(f"Film rank (1 = most-voted, top {top_n_zoom})")
    plt.ylabel("Cumulative % of pool's total votes")
    plt.title(f"Vote concentration by rank: {role} voters (zoomed to top {top_n_zoom})")
    plt.legend()
    plt.tight_layout()
    out_path_zoom = f"rank_concentration_{role.lower()}.png"
    plt.savefig(out_path_zoom, dpi=150)
    plt.close()
    print(f"Saved {out_path_zoom}")


def main():
    gender_map = load_gender_map(GENDER_CSV)
    votes = load_votes(VOTES_CSV, gender_map)

    for v in votes:
        v["role_norm"] = normalize_role(v["role"])

    out_lines = []

    for role in ["critic", "director"]:
        role_votes = [v for v in votes if v["role_norm"] == role]
        role_voters = set(v["voter"] for v in role_votes)

        male_votes = [v for v in role_votes if v["gender"] == "male"]
        female_votes = [v for v in role_votes if v["gender"] == "female"]
        unknown_votes = [v for v in role_votes if v["gender"] not in ("male", "female")]

        section = f"\n\n########## {role.upper()} VOTERS ##########"
        section += f"\n(total votes from {role}s: {len(role_votes)}, " \
                    f"male-directed: {len(male_votes)}, " \
                    f"female-directed: {len(female_votes)}, " \
                    f"unknown/mixed: {len(unknown_votes)}, " \
                    f"n_voters: {len(role_voters)})"
        print(section)
        out_lines.append(section)

        avg_picks_per_voter(role_votes, role_voters, out_lines)
        token_votes = token_voter_analysis(role_votes, role.upper(), out_lines)

        top_share_table(male_votes, f"{role.upper()} VOTERS - MALE-DIRECTED FILMS", out_lines)
        top_share_table(female_votes, f"{role.upper()} VOTERS - FEMALE-DIRECTED FILMS", out_lines)

        plot_lorenz_by_role(role, male_votes, female_votes, token_votes)

    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))
    print(f"\n\nWrote {OUT_REPORT}")


if __name__ == "__main__":
    main()
