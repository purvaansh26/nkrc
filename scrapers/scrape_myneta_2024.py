"""
Collect MyNeta (ADR) affidavit summaries for every Punjab candidate, Lok Sabha 2024.

Run from the nrc folder:   python scrapers/scrape_myneta_2024.py      (takes ~3 minutes)
Output: data/myneta_2024_punjab.csv     one row per candidate found on a seat page
        data/myneta_2024_gaps.csv       values MyNeta does not publish as text (fill by hand)
        data/myneta_2024_unplaced.csv   candidates seen only on the all-Punjab list (no seat yet)

MyNeta shows some values as images and adds some rows with scrambled scripts.
This script does NOT try to get around that: it reads only what is published as text.
"""
import csv
import re
import time
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://www.myneta.info/LokSabha2024/"
SEAT_URL = BASE + "index.php?action=show_candidates&constituency_id={cid}"
LIST_URL = BASE + "index.php?action=show_constituencies&state_id=28&page={page}"
PROBE_IDS = range(330, 371)          # MyNeta's numbers for Punjab seats sit around Sangrur (350)
HEADERS = {"User-Agent": "Netaji ka Report Card - student research project"}
PAUSE = 3                            # seconds between requests: be polite
TODAY = date.today().isoformat()


def get(url):
    time.sleep(PAUSE)
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.text


def rupees(td):
    """'Rs 58,80,000 ~ 58 Lacs+' -> 5880000. Image or blank -> None (not collected)."""
    if td.find("img"):
        return None
    m = re.search(r"Rs\s*([\d,]+)", td.get_text(" ", strip=True).replace("\xa0", " "))
    return int(m.group(1).replace(",", "")) if m else None


def parse_rows(html, seat, url):
    """Read every 8-column candidate row published as text. Returns (rows, missing serials)."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) != 8 or not tds[0].get_text(strip=True).isdigit():
            continue
        link = tds[1].find("a", href=re.compile(r"candidate_id=\d+"))
        if not link:
            continue
        cid = re.search(r"candidate_id=(\d+)", link["href"]).group(1)
        cases = tds[3].get_text(strip=True)
        age = tds[5].get_text(strip=True)
        rows.append({
            "seat": seat,
            "myneta_sno": int(tds[0].get_text(strip=True)),
            "candidate_id": int(cid),
            "name": link.get_text(strip=True),
            "winner": "Winner" in tds[1].get_text(" ", strip=True),
            "party": tds[2].get_text(strip=True),
            "criminal_cases": int(cases) if cases.isdigit() else None,
            "education": tds[4].get_text(strip=True) or None,
            "age": int(age) if age.isdigit() else None,
            "total_assets": rupees(tds[6]),
            "liabilities": rupees(tds[7]),
            "myneta_url": BASE + "candidate.php?candidate_id=" + cid,
            "source_url": url,
            "fetched_on": TODAY,
        })
    seen = {r["myneta_sno"] for r in rows}
    missing = [s for s in range(1, max(seen, default=0) + 1) if s not in seen]
    return rows, missing


def seat_title(html):
    m = re.search(r"List of Candidates in (.+?)\s*:\s*PUNJAB", html)
    return m.group(1).strip() if m else None


def last_page(html):
    m = re.search(r"of\s*<strong>(\d+)</strong>\s*pages", html)
    return int(m.group(1)) if m else 1


def write(path, data):
    if not data:
        print(f"  (nothing to write to {path})")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
        w.writeheader()
        w.writerows(data)


def main():
    Path("data").mkdir(exist_ok=True)

    # 1. Find the 13 Punjab seat pages.
    seats = {}
    for cid in PROBE_IDS:
        url = SEAT_URL.format(cid=cid)
        try:
            name = seat_title(get(url))
        except requests.RequestException:
            continue
        if name:
            seats[name] = url
            print(f"found seat {len(seats):>2}: {name} (constituency_id={cid})")
        if len(seats) == 13:
            break
    if len(seats) != 13:
        print(f"WARNING: found {len(seats)} Punjab seats, expected 13")

    # 2. Read each seat page.
    rows, gaps = [], []
    for seat, url in sorted(seats.items()):
        seat_rows, missing = parse_rows(get(url), seat, url)
        rows += seat_rows
        gaps += [{"seat": seat, "myneta_sno": s, "candidate_id": None, "name": None,
                  "missing": "whole row", "check_at": url} for s in missing]
        print(f"{seat:<16} {len(seat_rows):>2} rows as text, {len(missing)} hidden rows")

    # 3. Read the all-Punjab list once; use its plain-text values to fill gaps.
    first = get(LIST_URL.format(page=1))
    listed, _ = parse_rows(first, None, LIST_URL.format(page=1))
    for page in range(2, last_page(first) + 1):
        url = LIST_URL.format(page=page)
        page_rows, _ = parse_rows(get(url), None, url)
        listed += page_rows
    print(f"All-Punjab list: {len(listed)} rows as text")
    by_id = {r["candidate_id"]: r for r in listed}

    filled = 0
    for r in rows:
        other = by_id.get(r["candidate_id"])
        for col in ("total_assets", "liabilities"):
            if r[col] is None and other and other[col] is not None:
                r[col] = other[col]
                r["source_url"] += " | " + other["source_url"]
                filled += 1
            if r[col] is None:
                gaps.append({"seat": r["seat"], "myneta_sno": r["myneta_sno"],
                             "candidate_id": r["candidate_id"], "name": r["name"],
                             "missing": col, "check_at": r["myneta_url"]})
    placed = {r["candidate_id"] for r in rows}
    unplaced = [r for r in listed if r["candidate_id"] not in placed]

    write("data/myneta_2024_punjab.csv", rows)
    write("data/myneta_2024_gaps.csv", gaps)
    write("data/myneta_2024_unplaced.csv", unplaced)
    print(f"\n{len(rows)} candidates on seat pages; {filled} values filled from the all-Punjab list;")
    print(f"{len(gaps)} gaps left to fill by hand; {len(unplaced)} candidates seen only on the list.")


if __name__ == "__main__":
    main()