import base64
import os
from html import escape
from pathlib import Path
from statistics import median

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = url = os.environ.get("https://ltfwfawrttktgrcoyfxa.supabase.co") or st.secrets["https://ltfwfawrttktgrcoyfxa.supabase.co"]
key = os.environ.get("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imx0ZndmYXdydHRrdGdyY295ZnhhIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODY0NjE2MzgsImV4cCI6MjEwMjAzNzYzOH0.6_jjul9jEJp67tFPr7xVX4rxYBsFYCraWMB0szfrlUM") or st.secrets["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imx0ZndmYXdydHRrdGdyY295ZnhhIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODY0NjE2MzgsImV4cCI6MjEwMjAzNzYzOH0.6_jjul9jEJp67tFPr7xVX4rxYBsFYCraWMB0szfrlUM"]
sb = create_client(url, key)

st.set_page_config(page_title="Netaji ka Report Card", layout="wide")

PHOTO_CREDIT = "Background photo: [author], Wikimedia Commons, [licence]"

# ---------------- styles ----------------
st.markdown("""
<style>
.block-container {max-width: 1180px; padding-top: 1.5rem;}
h3 {margin-top: 1.2rem; color:#0f3d2a;}

.card {background:#ffffff; border:1px solid #d6e3da; border-radius:8px; overflow:hidden;
       padding:0 1.1rem 1rem; box-shadow: 0 12px 26px -20px rgba(15,61,42,.45);}
.card .seatname {background:#0f5c3a; color:#ffffff; margin:0 -1.1rem; padding:.65rem 1.1rem;
                 font-size:.78rem; letter-spacing:.12em; text-transform:uppercase; font-weight:700;}
.card .head {display:flex; gap:.85rem; align-items:center; margin:.9rem 0 .2rem;}
.card .photo {width:64px; height:80px; border-radius:4px; object-fit:cover; flex-shrink:0;
              background:#e8f0eb; border:1px solid #d6e3da;}
.card .initials {display:flex; align-items:center; justify-content:center;
                 font-weight:700; font-size:1.25rem; color:#0f5c3a;}
.card .name {font-size:1.35rem; font-weight:700; line-height:1.2; color:#16241c;}
.card .meta {font-size:.85rem; color:#4d5f55;}
.card .headline {display:flex; align-items:baseline; gap:.55rem; margin:1rem 0 .1rem;}
.card .headline .big {font-size:2.8rem; font-weight:700; line-height:1; color:#0f5c3a;
                      font-variant-numeric: tabular-nums;}
.card .headline .lbl {font-size:.85rem; color:#4d5f55; line-height:1.3;}
.card .sec {font-size:.72rem; letter-spacing:.1em; text-transform:uppercase; font-weight:700;
            color:#0f5c3a; border-top:1px solid #d6e3da; padding-top:.8rem; margin:1.1rem 0 .3rem;}
.card table, .card td {border:none;}
.card table {width:100%; border-collapse:collapse; font-size:.95rem;}
.card td {padding:.34rem 0; border-bottom:1px solid #e8f0eb !important; vertical-align:top;}
.card td.num {text-align:right; font-variant-numeric: tabular-nums; font-weight:600;}
.card td.num small {display:block; color:#6b7c72; font-size:.75rem; font-weight:400;}
.card .src {font-size:.75rem; color:#6b7c72; margin-top:.3rem;}
.card .na {font-size:.9rem; color:#4d5f55; font-style:italic; margin:.2rem 0;}
.card .context {background:#fdf6e3; border-left:3px solid #b8860b;
                padding:.6rem .8rem; margin-top:.9rem; font-size:.88rem;}
.bar {position:relative; height:7px; background:#e8f0eb; border-radius:4px; margin:.4rem 0 .15rem;}
.bar .fill {position:absolute; left:0; top:0; bottom:0; background:#0f5c3a; border-radius:4px;}
.bar .tick {position:absolute; top:-4px; width:2px; height:15px; background:#b8860b;}
.note {font-size:.82rem; color:#4d5f55;}
</style>
""", unsafe_allow_html=True)


# ---------------- small helpers ----------------
def one(x):
    if isinstance(x, list):
        return x[0] if x else {}
    return x or {}


def fmt(value, suffix=""):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "not collected"
    if isinstance(value, float):
        return f"{value:g}{suffix}"
    return f"{value}{suffix}"


def text(v):
    """None for missing values, including pandas NaN, so empty fields never print as 'nan'."""
    return v if isinstance(v, str) and v.strip() else None


def crore(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "not collected"
    return f"₹{value / 1e7:,.2f} crore"


def row(label, value, sub=None):
    extra = f"<small>{escape(sub)}</small>" if sub else ""
    return f"<tr><td>{escape(label)}</td><td class='num'>{escape(str(value))}{extra}</td></tr>"


def avatar(name, url):
    if url:
        return f"<img class='photo' src='{escape(url)}' alt='Photo of {escape(name)}'>"
    initials = "".join(w[0] for w in name.split()[:2]).upper()
    return f"<div class='photo initials'>{escape(initials)}</div>"


def bar(value, ref):
    if value is None:
        return ""
    tick = f"<span class='tick' style='left:{ref}%'></span>" if ref is not None else ""
    return f"<div class='bar'><span class='fill' style='width:{value}%'></span>{tick}</div>"


# ---------------- data: all 2024 candidates ----------------
@st.cache_data(ttl=600)
def load_candidates():
    res = (sb.table("candidacies")
                .select("candidacy_id, total_votes, result, age_at_nomination, myneta_url, "
                   "people(full_name), parties(name, abbreviation, is_independent, recognition_punjab), "
                   "affidavits(total_assets, total_liabilities, education_level, criminal_cases_declared), "
                   "contests(poll_date, electors, nota_votes, constituencies(constituency_name, reserved_category)), "
                   "terms(context_note, context_source, "
                   "parliamentary_performance(attendance_pct, debates_participated, questions_total))")
           .execute())
    rows = []
    for c in res.data:
        contest = one(c["contests"])
        seat = one(contest.get("constituencies"))
        party = one(c["parties"])
        aff = one(c["affidavits"])
        term = one(c["terms"])
        perf = one(term.get("parliamentary_performance")) if term else {}
        rows.append({
            "candidacy_id": c["candidacy_id"],
            "seat": seat.get("constituency_name"),
            "reserved": seat.get("reserved_category"),
            "nota_votes": contest.get("nota_votes"),
            "name": one(c["people"]).get("full_name"),
            "party": party.get("name"),
            "party_abbrev": party.get("abbreviation"),
            "recognition": party.get("recognition_punjab"),
            "age": c["age_at_nomination"],
            "education": aff.get("education_level"),
            "assets": aff.get("total_assets"),
            "liabilities": aff.get("total_liabilities"),
            "cases": aff.get("criminal_cases_declared"),
            "myneta_url": c["myneta_url"],
            "votes": c["total_votes"],
            "result": c["result"],
            "is_mp": bool(term),
            "context_note": term.get("context_note") if term else None,
            "context_source": term.get("context_source") if term else None,
            "attendance": perf.get("attendance_pct"),
            "debates": perf.get("debates_participated"),
            "questions": perf.get("questions_total"),
        })
    df = pd.DataFrame(rows)
    # ECI's 'valid votes' excludes NOTA, so a seat's valid votes = sum of its candidates' votes
    df["vote_share"] = 100 * df.votes / df.groupby("seat").votes.transform("sum")
    return df


def candidate_card(c, show_results):
    seat = escape(c.seat)
    if text(c.reserved) not in (None, "general"):
        seat += f" · {c.reserved.upper()} reserved"
    party = "Independent" if c.party == "Independent" else c.party
    ctx = ""
    if show_results and text(c.context_note):
        ctx = (f"<div class='context'><b>Context:</b> {escape(c.context_note)}"
               f"<div class='src'>Source: <a href='{escape(text(c.context_source) or '')}' target='_blank'>news report</a></div></div>")

    if not show_results:
        record = ""
    elif c.is_mp:
        record = f"""<table>
          {row("Attendance", fmt(c.attendance, "%"))}
          {row("Debates taken part in", fmt(c.debates))}
          {row("Questions asked", fmt(c.questions))}
        </table><div class='src'>Source: PRS Legislative Research</div>"""
    else:
        record = "<p class='na'>Not applicable: not a sitting MP.</p>"

    result = ""
    if show_results:
        record = "<div class='sec'>Record as MP since June 2024</div>" + record
        share = "not collected" if pd.isna(c.vote_share) else f"{c.vote_share:.2f}%"
        result = f"""<div class='sec'>2024 result</div><table>
          {row("Votes received", f"{int(c.votes):,}" if pd.notna(c.votes) else "not collected")}
          {row("Share of valid votes", share)}
          {row("Result", (c.result or "not collected").capitalize())}
        </table><div class='src'>Source: Election Commission of India, Statistical Report 33</div>"""

    cases = "not collected" if pd.isna(c.cases) else int(c.cases)
    link = (f" · <a href='{escape(c.myneta_url)}' target='_blank'>full affidavit details</a>"
            if text(c.myneta_url) else "")
    return f"""
    <div class='card'>
      <div class='seatname'>{seat}</div>
      <div class='head'>
        {avatar(c["name"], None)}
        <div>
          <div class='name'>{escape(c["name"])}</div>
          <div class='meta'>{escape(party)} · age {fmt(c.age)}</div>
        </div>
      </div>
      {ctx}
      <div class='sec'>Declared in sworn affidavit</div>
      <table>
        {row("Assets", crore(c.assets))}
        {row("Liabilities", crore(c.liabilities))}
        {row("Education", fmt(c.education))}
        {row("Criminal cases declared", cases)}
      </table>
      <div class='src'>Source: candidate's affidavit, via MyNeta/ADR{link}</div>
      {result}
      {record}
    </div>"""


# ---------------- data: sitting MPs (accountability view) ----------------
@st.cache_data(ttl=600)
def load_terms():
    res = (sb.table("terms")
           .select("context_note, context_source, "
                   "vote_share_pct, winning_margin_pct, votes_polled, runner_up_party, "
                   "constituencies(constituency_name, reserved_category), "
                   "mps(full_name, party, photo_url), "
                   "parliamentary_performance(attendance_pct, debates_participated, questions_total), "
                   "affidavits(total_assets, total_liabilities, education_level, criminal_cases_declared)")
           .eq("lok_sabha_number", 18)
           .execute())
    by_seat = {}
    for t in res.data:
        seat = one(t["constituencies"]).get("constituency_name")
        if seat:
            by_seat[seat] = t
    return dict(sorted(by_seat.items()))


METRICS = {
    "Attendance (%)": "attendance_pct",
    "Debates taken part in": "debates_participated",
    "Questions asked": "questions_total",
}


def medians(terms):
    out = {}
    for key in METRICS.values():
        vals = [one(t["parliamentary_performance"]).get(key) for t in terms.values()]
        vals = [v for v in vals if v is not None]
        out[key] = median(vals) if vals else None
    return out


def mp_card(seat_name, t, meds):
    cons = one(t["constituencies"])
    seat = escape(seat_name)
    if cons.get("reserved_category") not in (None, "general"):
        seat += f" · {cons['reserved_category'].upper()} reserved"
    mp = one(t["mps"])
    perf = one(t["parliamentary_performance"])
    aff = one(t["affidavits"])
    ctx = ""
    if t.get("context_note"):
        src = escape(t.get("context_source") or "")
        ctx = (f"<div class='context'><b>Context:</b> {escape(t['context_note'])}"
               f"<div class='src'>Source: <a href='{src}' target='_blank'>news report</a></div></div>")
    m_att, m_deb, m_q = meds["attendance_pct"], meds["debates_participated"], meds["questions_total"]
    att = perf.get("attendance_pct")
    return f"""
    <div class='card'>
      <div class='seatname'>{seat}</div>
      <div class='head'>
        {avatar(mp.get('full_name', ''), mp.get('photo_url'))}
        <div>
          <div class='name'>{escape(mp.get('full_name', ''))}</div>
          <div class='meta'>{escape(mp.get('party') or '')} · elected 2024</div>
        </div>
      </div>
      {ctx}
      <div class='headline'><span class='big'>{escape(fmt(att, "%"))}</span><span class='lbl'>attendance in<br>Parliament</span></div>
      <div class='sec'>In Parliament</div>
      <table>{row("Attendance", fmt(att, "%"), None if m_att is None else f"Punjab median {fmt(m_att, '%')}")}</table>
      {bar(att, m_att)}
      <table>
        {row("Debates taken part in", fmt(perf.get("debates_participated")),
             None if m_deb is None else f"Punjab median {fmt(m_deb)}")}
        {row("Questions asked", fmt(perf.get("questions_total")),
             None if m_q is None else f"Punjab median {fmt(m_q)}")}
      </table>
      <div class='src'>Source: PRS Legislative Research. The mark shows the median of Punjab's MPs.</div>
      <div class='sec'>Declared in affidavit</div>
      <table>
        {row("Assets", crore(aff.get("total_assets")))}
        {row("Liabilities", crore(aff.get("total_liabilities")))}
        {row("Education", fmt(aff.get("education_level")))}
        {row("Criminal cases declared", fmt(aff.get("criminal_cases_declared")))}
      </table>
      <div class='src'>Source: candidate's own affidavit, via MyNeta/ADR</div>
    </div>"""


# ---------------- background and masthead ----------------
_photo = Path(__file__).parent / "assets" / "parliament.jpg"
_bg_fixed = ""
if _photo.exists():
    _b64 = base64.b64encode(_photo.read_bytes()).decode()
    _bg_fixed = f", url('data:image/jpeg;base64,{_b64}') center / cover no-repeat fixed"

st.markdown(f"""
<style>
.stApp {{background:linear-gradient(rgba(14,90,56,.88), rgba(14,90,56,.88)){_bg_fixed}, #0e5a38;}}
.stApp header {{background:transparent;}}
.masthead .inner {{padding:3.5rem 0 2rem;}}
@media (max-width: 640px) {{ .masthead h1 {{font-size:2.6rem;}} }}
.st-key-panel_seat, .st-key-panel_compare, .st-key-panel_mps, .st-key-panel_chart, .st-key-panel_table {{
    background:#f6f8f6; border-radius:10px; padding:1.4rem 1.6rem 1.6rem;
    box-shadow:0 18px 40px -24px rgba(0,0,0,.55); margin-bottom:1.4rem;}}
.stTabs [data-baseweb="tab-list"] {{gap:.4rem;}}
.stTabs [data-baseweb="tab"] {{background:rgba(255,255,255,.12); color:#ffffff; border-radius:6px 6px 0 0; padding:.5rem 1rem;}}
.stTabs [aria-selected="true"] {{background:#f6f8f6; color:#0f3d2a;}}
.page-foot {{color:#cfe8d9; font-size:.8rem; margin:1rem 0 2rem;}}
.masthead .kicker {{font-size:.8rem; letter-spacing:.16em; text-transform:uppercase; font-weight:700; color:#cfe8d9;}}
.masthead h1 {{color:#fff; font-size:4rem; font-weight:600; line-height:1.02; margin:.5rem 0 1rem; padding:0;}}
.masthead .tag {{color:#fff; font-size:1.5rem; font-weight:600; margin:0 0 .6rem;}}
.masthead p {{color:#e6f3eb; font-size:1.1rem; max-width:40rem; margin:0;}}
.masthead .disclaimer {{font-size:.8rem; color:#cfe8d9; margin-top:1.6rem;}}
</style>
<div class='masthead'><div class='inner'>
  <div class='kicker'>Punjab pilot · Lok Sabha 2024</div>
  <h1>Netaji ka<br>Report Card</h1>
  <div class='tag'>Parliamentary facts, not campaign ads.</div>
  <p>Every candidate who stood in your seat, side by side, from their sworn affidavits and official records.
     No ratings, only the facts and where each one comes from.</p>
  <div class='disclaimer'>An independent student project. Not affiliated with the Lok Sabha Secretariat,
     the Government of India, or any political party.</div>
</div></div>
""", unsafe_allow_html=True)

cands = load_candidates()
seats = sorted(cands.seat.dropna().unique())

tab_cand, tab_mp = st.tabs(["Candidates in your seat", "Sitting MPs: accountability"])

# ================= TAB 1: candidates in one seat =================
with tab_cand:
    with st.container(key="panel_seat"):
        if "seat" not in st.session_state:
            from_url = st.query_params.get("seat")
            st.session_state.seat = from_url if from_url in seats else seats[0]
        seat = st.selectbox("Your constituency", seats, key="seat")
        st.query_params["seat"] = seat

        sc = cands[cands.seat == seat].sort_values("name")
        n_ind = (sc.party == "Independent").sum()
        st.subheader(f"{len(sc)} candidates stood in {seat}")
        st.caption(f"{len(sc) - n_ind} from parties, {n_ind} independent. Listed alphabetically: "
                   "we don't have ECI's ballot order yet, and sorting by votes would favour the winner.")

        show_results = st.toggle("Show the 2024 result and the winner's record as MP", value=False,
                                 help="Off by default: before polling day, a voter could see the affidavits "
                                      "but not the result.")

        def seat_table(rows):
            table = pd.DataFrame({
                "Candidate": rows["name"],
                "Party": rows.party,
                "Age": rows.age,
                "Education": rows.education,
                "Assets (₹ crore)": rows.assets / 1e7,
                "Liabilities (₹ crore)": rows.liabilities / 1e7,
                "Criminal cases": rows.cases,
            })
            if show_results:
                table["Votes"] = rows.votes
                table["Vote share (%)"] = rows.vote_share
                table["Now MP"] = rows.is_mp.map({True: "Yes", False: ""})
            st.dataframe(
                table, hide_index=True, width="stretch", height=35 * (len(table) + 1) + 3,
                column_config={
                    "Candidate": st.column_config.TextColumn(width="medium"),
                    "Party": st.column_config.TextColumn(width="medium"),
                    "Age": st.column_config.NumberColumn(width="small"),
                    "Assets (₹ crore)": st.column_config.NumberColumn(format="%.2f"),
                    "Liabilities (₹ crore)": st.column_config.NumberColumn(format="%.2f"),
                    "Vote share (%)": st.column_config.NumberColumn(format="%.2f"),
                },
            )

        # Grouped by the party's legal status with the Election Commission, not by votes,
        # so the grouping is the same before and after polling day.
        main = sc[sc.recognition.isin(["national", "state"])]
        rest = sc[~sc.recognition.isin(["national", "state"])]
        st.markdown("**Recognised parties** (national parties, and state parties recognised in Punjab)")
        seat_table(main)
        n_other = (rest.recognition == "other").sum()
        with st.expander(f"Other registered parties ({n_other}) and independents ({len(rest) - n_other})"):
            seat_table(rest)
        st.caption("Groups follow each party's status with the Election Commission of India "
                   "(Notifications 56/25/2024/PPS-II NP and SP, 23 March 2024), not votes or popularity. "
                   "Click a column header to sort. Criminal cases are what each candidate declared in their "
                   "sworn affidavit; they can include pending cases, which are allegations no court has decided, "
                   "not convictions. Sources: candidates' affidavits via MyNeta/ADR; "
                   "results from ECI Statistical Report 33.")

    with st.container(key="panel_compare"):
        st.subheader("Compare candidates side by side")
        ids = sc.candidacy_id.tolist()
        label = dict(zip(sc.candidacy_id, sc["name"] + " (" + sc.party + ")"))
        picked = st.multiselect("Pick up to three candidates", ids, format_func=label.get,
                                max_selections=3, key=f"cmp_{seat}")
        if picked:
            cols = st.columns(len(picked), gap="large")
            for col, cid in zip(cols, picked):
                with col:
                    st.markdown(candidate_card(sc[sc.candidacy_id == cid].iloc[0], show_results),
                                unsafe_allow_html=True)
        else:
            st.caption("Nothing is pre-selected, so no candidate is put forward ahead of the others.")

# ================= TAB 2: sitting MPs =================
with tab_mp:
    terms = load_terms()
    meds = medians(terms)
    names = list(terms)

    with st.container(key="panel_mps"):
        st.subheader("Compare sitting MPs")
        st.caption("Each MP's record since June 2024. This compares MPs from different seats; "
                   "to choose between candidates in your own seat, use the first tab.")
        if "mps" not in st.session_state:
            from_url = [s for s in st.query_params.get_all("mp") if s in terms][:3]
            st.session_state.mps = from_url or names[:2]
        picked_mps = st.multiselect("Choose up to three seats", names, key="mps", max_selections=3)
        if picked_mps:
            st.query_params["mp"] = picked_mps
        elif "mp" in st.query_params:
            del st.query_params["mp"]
        if picked_mps:
            cols = st.columns(len(picked_mps), gap="large")
            for col, s in zip(cols, picked_mps):
                with col:
                    st.markdown(mp_card(s, terms[s], meds), unsafe_allow_html=True)

    rows = []
    for s, t in terms.items():
        mp = one(t["mps"])
        perf = one(t["parliamentary_performance"])
        rows.append({"Seat": s, "MP": mp.get("full_name"), "Party": mp.get("party"),
                     "attendance_pct": perf.get("attendance_pct"),
                     "debates_participated": perf.get("debates_participated"),
                     "questions_total": perf.get("questions_total"),
                     "has_context": bool(t.get("context_note")),
                     "Context": "See card" if t.get("context_note") else ""})
    df = pd.DataFrame(rows)

    with st.container(key="panel_chart"):
        st.subheader("Where each MP stands")
        label_m = st.radio("Measure", list(METRICS), horizontal=True)
        key = METRICS[label_m]
        plot = df.dropna(subset=[key]).copy()
        plot["Selected"] = plot["Seat"].isin(picked_mps)
        plot["value"] = plot[key]
        base = alt.Chart(plot).encode(
            x=alt.X("value:Q", title=label_m, scale=alt.Scale(zero=True)),
            y=alt.Y("MP:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
        )
        dots = base.mark_point(filled=True, size=150, opacity=1).encode(
            color=alt.condition(alt.datum.Selected, alt.value("#0f5c3a"), alt.value("#c5d3ca")),
            shape=alt.condition(alt.datum.has_context, alt.value("diamond"), alt.value("circle")),
            tooltip=[alt.Tooltip("MP:N"), alt.Tooltip("Seat:N"), alt.Tooltip("Party:N"),
                     alt.Tooltip("value:Q", title=label_m), alt.Tooltip("Context:N")],
        )
        layers = [dots]
        if meds[key] is not None:
            layers.append(alt.Chart(pd.DataFrame({"m": [meds[key]]})).mark_rule(
                color="#b8860b", strokeDash=[4, 3]).encode(x="m:Q"))
        st.altair_chart(alt.layer(*layers).properties(height=34 * len(plot) + 40),
                        width="stretch")
        unit = "%" if key == "attendance_pct" else ""
        st.caption(f"Dark dots are the seats you picked. The dashed line is the Punjab median "
                   f"({fmt(meds[key], unit)}). A diamond means the MP has a context note: open their card "
                   "before reading the number. Source: PRS Legislative Research.")

    with st.container(key="panel_table"):
        st.subheader(f"All {len(df)} sitting MPs")
        parties = sorted(df["Party"].dropna().unique())
        chosen = st.multiselect("Filter by party (leave empty for all)", parties)
        view = df[df["Party"].isin(chosen)] if chosen else df
        st.dataframe(
            view[["Seat", "MP", "Party", "attendance_pct", "debates_participated",
                  "questions_total", "Context"]],
            hide_index=True, width="stretch", height=35 * (len(view) + 1) + 3,
            column_config={
                "attendance_pct": st.column_config.ProgressColumn(
                    "Attendance", min_value=0, max_value=100, format="%.0f%%"),
                "debates_participated": st.column_config.NumberColumn("Debates"),
                "questions_total": st.column_config.NumberColumn("Questions"),
            },
        )

st.markdown("<p class='page-foot'>\"not collected\" means we don't have a sourced figure yet. It does not mean zero. "
            "\"Not applicable\" means the measure doesn't apply to that candidate. "
            "MP photos: official Lok Sabha member profiles (sansad.in). "
            f"{"Background photo: Ministry of Parliamentary Affairs, Government of India, via Wikimedia Commons "
                "(Government Open Data License - India)"}</p>",
            unsafe_allow_html=True)