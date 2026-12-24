# Netaji ka Report Card

A neutral, source-cited tool for voters to compare every candidate standing in their Lok Sabha seat, using public records instead of campaign ads. Pilot: Punjab, 13 seats, 2024 election.

## What's here
- `scrapers/` – Python pipeline: ECI Statistical Report 33 (votes) + MyNeta/ADR (affidavits) → matched data for all 328 candidates (327 matched automatically)
- `migrations/` – PostgreSQL (Supabase) schema and an all-or-nothing load with built-in integrity checks
- `data/` – the cleaned CSVs at each step
- `app.py` – Streamlit app: side-by-side candidate comparison per seat; sitting MPs' record (attendance, debates, questions) against the state median

## Principles
Every figure cites its source. Unknown values stay blank, never zero. Pending criminal cases are shown as allegations, not guilt.

## Sources
Election Commission of India · ADR/MyNeta · PRS Legislative Research

## Status
In progress. Planned: RAG over party manifestos, promise tracker, OCR of Form 26 affidavits.
