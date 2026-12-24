"""
Extract Punjab's 2024 Lok Sabha results from ECI Statistical Report 33
("Constituency Wise Detailed Result") and check them.

Run from the nrc folder:  python scrapers/parse_report33.py
Input : raw/33-Constituency-Wise-Detailed-Result.xls  (downloaded from eci.gov.in/statistical-reports)
Output: data/punjab_2024_contests.csv     one row per seat (electors, votes polled, NOTA)
        data/punjab_2024_candidates.csv   one row per candidate (NOTA excluded)
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import xlrd

SRC = Path("raw/33-Constituency-Wise-Detailed-Result.xls")
SOURCE = "ECI Statistical Report 33 (GE Lok Sabha 2024), eci.gov.in/statistical-reports"
COLS = ["state", "pc", "candidate", "gender", "age", "category", "party", "symbol",
        "votes_polled", "valid_votes", "general_votes", "postal_votes", "total_votes",
        "pct_electors", "pct_polled", "pct_valid", "electors"]


def load():
    # The ECI file has a harmless format defect; xlrd can read it if told to ignore it.
    book = xlrd.open_workbook(SRC, ignore_workbook_corruption=True)
    sh = book.sheet_by_index(0)
    df = pd.DataFrame([sh.row_values(r) for r in range(3, sh.nrows)], columns=COLS)
    df = df[df.state.str.strip().str.lower() == "punjab"].copy()
    for c in ["candidate", "gender", "category", "party", "symbol", "pc"]:
        df[c] = df[c].astype(str).str.strip().replace("", None)
    for c in ["age", "votes_polled", "valid_votes", "general_votes", "postal_votes",
              "total_votes", "electors"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    df["is_nota"] = df.candidate.str.upper().eq("NOTA")
    return df


def check(df):
    problems = []
    if df.pc.nunique() != 13:
        problems.append(f"expected 13 seats, found {df.pc.nunique()}")
    for pc, g in df.groupby("pc"):
        if g.is_nota.sum() != 1:
            problems.append(f"{pc}: expected one NOTA row")
        if (g.general_votes + g.postal_votes != g.total_votes).any():
            problems.append(f"{pc}: general + postal != total")
        for col in ["valid_votes", "votes_polled", "electors"]:
            if g[col].nunique() != 1:
                problems.append(f"{pc}: {col} differs between rows")
        # ECI's 'Valid Votes' excludes NOTA, so candidates alone must add up to it.
        if g[~g.is_nota].total_votes.sum() != g.valid_votes.iloc[0]:
            problems.append(f"{pc}: candidate votes do not add up to Valid Votes")
    return problems


def main():
    df = load()
    problems = check(df)
    if problems:
        print("CHECKS FAILED:\n  " + "\n  ".join(problems))
        sys.exit(1)

    today = date.today().isoformat()
    contests = (df.groupby("pc", sort=True)
                  .agg(electors=("electors", "first"),
                       votes_polled=("votes_polled", "first"),
                       valid_votes=("valid_votes", "first"))
                  .reset_index().rename(columns={"pc": "seat"}))
    nota = df[df.is_nota].set_index("pc").total_votes
    contests["nota_votes"] = contests.seat.map(nota)
    contests["source"], contests["fetched_on"] = SOURCE, today

    cands = df[~df.is_nota].copy()
    cands["result"] = "lost"
    winners = cands.groupby("pc").total_votes.idxmax()
    cands.loc[winners, "result"] = "won"
    cands = cands.rename(columns={"pc": "seat", "age": "age_at_nomination",
                                  "party": "party_abbrev"})
    cands["source"], cands["fetched_on"] = SOURCE, today
    cands = cands[["seat", "candidate", "gender", "age_at_nomination", "category",
                   "party_abbrev", "symbol", "general_votes", "postal_votes",
                   "total_votes", "result", "source", "fetched_on"]]

    Path("data").mkdir(exist_ok=True)
    contests.to_csv("data/punjab_2024_contests.csv", index=False)
    cands.to_csv("data/punjab_2024_candidates.csv", index=False)
    print(f"All checks passed: 13 seats, {len(cands)} candidates.")
    print(contests[["seat", "electors", "valid_votes", "nota_votes"]].to_string(index=False))


if __name__ == "__main__":
    main()
    