"""
Match each ECI candidate (votes) to its MyNeta row (affidavit summary).

Run from the nrc folder:  python scrapers/match_eci_myneta.py
Input : data/punjab_2024_candidates.csv, data/myneta_2024_punjab.csv, data/myneta_2024_unplaced.csv
Output: data/matched_2024.csv      one row per ECI candidate, with MyNeta fields where matched
        data/match_review.csv      pairs that need a human look (low score or unmatched)
"""
import re
from difflib import SequenceMatcher

import pandas as pd

TITLES = {"DR", "ADV", "ADVOCATE", "ER", "MASTER", "PROF", "CAPTAIN", "FOJI", "SHRI", "SMT"}


def norm_name(s):
    s = re.sub(r"\(.*?\)", " ", str(s).upper())          # drop bracketed nicknames
    s = re.sub(r"\bS/O\b.*", " ", s)                     # drop 'S/O father' suffix
    s = re.sub(r"[^A-Z ]", " ", s)
    return [t for t in s.split() if t not in TITLES]


def norm_seat(s):
    return re.sub(r"\s*\(SC\)\s*", "", str(s)).strip().upper()


def score(eci, mn):
    a, b = norm_name(eci["candidate"]), norm_name(mn["name"])
    tokens = len(set(a) & set(b)) / max(len(set(a) | set(b)), 1)
    chars = SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()
    s = 0.5 * tokens + 0.5 * chars
    if pd.notna(eci["age_at_nomination"]) and pd.notna(mn["age"]):
        s += 0.3 if int(eci["age_at_nomination"]) == int(mn["age"]) else -0.3
    return round(s, 3)


def best_pairs(eci, mn):
    """Greedy one-to-one matching: highest score first."""
    cands = sorted(((score(e, m), i, j) for i, e in eci.iterrows() for j, m in mn.iterrows()),
                   reverse=True)
    used_e, used_m, out = set(), set(), []
    for s, i, j in cands:
        if i in used_e or j in used_m or s < 0.6:
            continue
        used_e.add(i); used_m.add(j); out.append((i, j, s))
    return out


def main():
    eci = pd.read_csv("data/punjab_2024_candidates.csv")
    eci["seat_key"] = eci.seat.map(norm_seat)
    mn = pd.read_csv("data/myneta_2024_punjab.csv")
    mn["seat_key"] = mn.seat.map(norm_seat)
    unplaced = pd.read_csv("data/myneta_2024_unplaced.csv")
    for df in (mn, unplaced):          # the scraper appended the same URL twice; tidy it
        df["source_url"] = df.source_url.map(lambda u: " | ".join(dict.fromkeys(str(u).split(" | "))))

    matches = []
    for seat in sorted(eci.seat_key.unique()):           # 1. within each seat
        e, m = eci[eci.seat_key == seat], mn[mn.seat_key == seat]
        matches += [(i, j, s, "seat page") for i, j, s in best_pairs(e, m)]

    done_e = {i for i, _, _, _ in matches}               # 2. leftovers vs the all-Punjab list
    rest = eci[~eci.index.isin(done_e)]
    pairs = best_pairs(rest, unplaced)
    matches += [(i, j, s, "all-Punjab list") for i, j, s in pairs]

    cols = ["candidate_id", "name", "party", "criminal_cases", "education", "age",
            "total_assets", "liabilities", "myneta_url", "source_url"]
    out = eci.drop(columns="seat_key").copy()
    for c in cols:
        out["mn_" + c] = None
    out["match_score"], out["match_via"] = None, None
    for i, j, s, via in matches:
        src = mn if via == "seat page" else unplaced
        for c in cols:
            out.at[i, "mn_" + c] = src.at[j, c]
        out.at[i, "match_score"], out.at[i, "match_via"] = s, via

    out.to_csv("data/matched_2024.csv", index=False)
    review = out[out.match_score.isna() | (out.match_score.astype(float) < 1.0)]
    review[["seat", "candidate", "age_at_nomination", "party_abbrev", "mn_name", "mn_age",
            "mn_party", "match_score", "match_via"]].to_csv("data/match_review.csv", index=False)

    used_unplaced = {j for _, j, _, via in matches if via == "all-Punjab list"}
    print(f"ECI candidates: {len(out)} | matched: {out.match_score.notna().sum()} "
          f"(seat page {sum(v == 'seat page' for *_, v in matches)}, "
          f"all-Punjab list {len(used_unplaced)}) | unmatched: {out.match_score.isna().sum()}")
    print(f"Unplaced MyNeta rows left over: {len(unplaced) - len(used_unplaced)}")
    print(f"Rows to review (score < 1.0 or unmatched): {len(review)}")


if __name__ == "__main__":
    main()