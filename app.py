import json
import os
import re

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

MODEL = "openai/gpt-oss-20b"
SAMPLE_PATH = "data/air_quality.csv"
REQUIRED = ["date", "city", "pm25", "pm10", "no2", "aqi"]
# (name, lowest, highest, colour) - India CPCB ranges
AQI_CATEGORIES = [
    ("Good", 0, 50, "#009966"),
    ("Satisfactory", 51, 100, "#9acd32"),
    ("Moderate", 101, 200, "#ffde33"),
    ("Poor", 201, 300, "#ff9933"),
    ("Very Poor", 301, 400, "#cc0033"),
    ("Severe", 401, None, "#7e0023"),
]
CATEGORY_RE = re.compile(r"\b(very[\s-]+poor|good|satisfactory|moderate|poor|severe)\b", re.I)
MEDICAL_RE = re.compile(r"\b(medicines?|medications?|inhalers?|tablets?|dos(e|age)|diagnos\w*|treatments?)\b", re.I)

WORD_RULE = (
    "Do not use the words good, satisfactory, moderate, poor or severe except as the given "
    "category name. Never name a category for the best or worst day. Use only the numbers "
    "in DATA and do not calculate new ones. Reply with raw JSON only."
)
REPORT_PROMPT = (
    "Write a clear, natural weekly air-quality report for the public, 150 to 160 words, using DATA. "
    "Use short paragraphs: (1) city, dates, days_available out of 7, weekly_category and average AQI; "
    "(2) average PM2.5, PM10 and NO2, explaining in plain words what each pollutant is and its "
    "common sources; (3) best and worst day with their AQI; (4) practical, general advice on "
    "reducing exposure to and contribution to air pollution. "
    "Write only complete sentences, never lists of values. Give advice about air pollution only, "
    "not heat or weather. Every sentence must add new information. Do not repeat phrases or pad "
    "sentences. Do not judge pollutant values against limits or thresholds. "
    "Name the weekly_category exactly as given. "
    'Format: {"category": "<weekly_category>", "report": "<text>"}. ' + WORD_RULE
)
PRECAUTIONS_PROMPT = (
    "Give exactly 3 short, general, safe precautions for the public about outdoor AIR POLLUTION, "
    "suited to the weekly_category in DATA (India AQI scale). Each must relate to air quality. "
    "Do not give advice about heat, sun or weather. No medicines, diagnosis or treatment advice. "
    'Format: {"category": "<weekly_category>", "precautions": ["...", "...", "..."]}. ' + WORD_RULE
)
COMPARE_PROMPT = (
    "Compare the two cities in DATA for the same week in one paragraph of 80 to 100 words. "
    "Compare their average AQI, PM2.5, PM10 and NO2 using the numbers in DATA, and say which "
    "city had the lower average AQI. For each city include this exact sentence: "
    "'<city> is in the <weekly_category> category.' Do not mention a category anywhere else. "
    'Format: {"categories": {"<city>": "<weekly_category>"}, "paragraph": "<text>"}. ' + WORD_RULE
)


def round_half_up(value):
    return int(value + 0.5)  # AQI is never negative here


def category(aqi):
    value = round_half_up(aqi)
    for name, _, high, _ in AQI_CATEGORIES:
        if high is None or value <= high:
            return name


def load_data(source):
    try:
        raw = pd.read_csv(source, dtype=str)
    except Exception as e:
        st.error(f"The file is empty or unreadable: {e}")
        st.stop()
    raw.columns = raw.columns.str.strip().str.lower()
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        st.error("Missing required column(s): " + ", ".join(missing))
        st.stop()
    if raw.empty:
        st.error("The file has no data rows.")
        st.stop()

    df = raw[REQUIRED].copy()
    df["city"] = df["city"].str.strip()
    df["date"] = pd.to_datetime(df["date"].str.strip(), format="%Y-%m-%d", errors="coerce")
    for col in ["pm25", "pm10", "no2", "aqi"]:
        num = pd.to_numeric(df[col], errors="coerce")
        # text, negative and infinite values become missing
        df[col] = num.where(num.between(0, float("inf"), inclusive="left"))

    checks = [
        ("missing city", lambda d: d["city"].isna() | (d["city"] == "")),
        ("invalid date", lambda d: d["date"].isna()),
        ("invalid or negative AQI", lambda d: d["aqi"].isna()),
        ("duplicate city and date", lambda d: d.duplicated(["city", "date"])),
    ]
    for label, check in checks:
        bad = check(df)
        if bad.any():
            st.warning(f"Dropped {bad.sum()} row(s): {label}.")
            df = df[~bad]
    if df.empty:
        st.error("No valid rows are left after cleaning.")
        st.stop()
    high = (df["aqi"].apply(round_half_up) > 500).sum()
    if high:
        st.warning(f"{high} row(s) have AQI above 500. They are kept and counted as Severe.")
    df["week"] = df["date"] - pd.to_timedelta(df["date"].dt.weekday, unit="D")
    return raw, df.sort_values(["city", "date"])


def summarise(rows):
    rows = rows.sort_values("date")  # ties go to the earliest date
    best, worst = rows.loc[rows["aqi"].idxmin()], rows.loc[rows["aqi"].idxmax()]
    start = rows["week"].iloc[0]

    def avg(col):
        value = rows[col].mean()
        return None if pd.isna(value) else round(float(value), 1)

    def day(r):
        return {"date": f"{r['date']:%Y-%m-%d}", "aqi": float(r["aqi"])}

    return {
        "city": rows["city"].iloc[0],
        "week_start": f"{start:%Y-%m-%d}",
        "week_end": f"{start + pd.Timedelta(days=6):%Y-%m-%d}",
        "avg_pm25": avg("pm25"),
        "avg_pm10": avg("pm10"),
        "avg_no2": avg("no2"),
        "avg_aqi": avg("aqi"),
        "weekly_category": category(rows["aqi"].mean()),
        "best_day": day(best),
        "worst_day": day(worst),
        "days_available": len(rows),
    }


def trend_chart(rows):
    top = max(550, rows["aqi"].max() * 1.1)
    edges = [0, 50.5, 100.5, 200.5, 300.5, 400.5, top]
    names = [c[0] for c in AQI_CATEGORIES]
    bands = pd.DataFrame({"low": edges[:-1], "high": edges[1:], "category": names})
    scale = alt.Scale(domain=[0, top], nice=False)
    background = alt.Chart(bands).mark_rect(opacity=0.3).encode(
        y=alt.Y("low:Q", scale=scale, title="AQI"),
        y2="high:Q",
        color=alt.Color(
            "category:N",
            scale=alt.Scale(domain=names, range=[c[3] for c in AQI_CATEGORIES]),
        ),
    )
    line = alt.Chart(rows[["date", "aqi"]]).mark_line(point=True, color="black").encode(
        x=alt.X("date:T", title="Date"),
        y=alt.Y("aqi:Q", scale=scale),
        tooltip=["date:T", "aqi:Q"],
    )
    return (background + line).properties(height=380)


def bad_words(text, allowed):
    found = {" ".join(re.split(r"[\s-]+", w.lower())) for w in CATEGORY_RE.findall(text)}
    return found, found - {a.lower() for a in allowed}


def check_report(data, stats):
    expected = stats["weekly_category"]
    text = data.get("report")
    if data.get("category") != expected:
        return None, f"AI category {data.get('category')!r} does not match {expected!r}."
    if not isinstance(text, str) or not text.strip():
        return None, "The AI returned an empty report."
    found, wrong = bad_words(text, [expected])
    if wrong:
        return None, f"Report uses other category word(s): {', '.join(wrong)}."
    if expected.lower() not in found:
        return None, f"Report does not name the category {expected}."
    words = len(text.split())
    if not 135 <= words <= 165:
        return None, f"Wrong word count: {words} (needs 135-165). Please try again."
    return text.strip(), None


def check_precautions(data, stats):
    expected = stats["weekly_category"]
    items = data.get("precautions")
    if data.get("category") != expected:
        return None, f"AI category {data.get('category')!r} does not match {expected!r}."
    if (not isinstance(items, list) or len(items) != 3
            or not all(isinstance(i, str) and i.strip() for i in items)):
        return None, "The AI did not return exactly 3 precautions."
    joined = " ".join(items)
    if bad_words(joined, [expected])[1]:
        return None, "Precautions use a different category word."
    if MEDICAL_RE.search(joined):
        return None, "Precautions contain medicine, diagnosis or treatment wording."
    return "\n".join(f"{n}. {i.strip()}" for n, i in enumerate(items, 1)), None


def check_comparison(data, first, second):
    expected = {s["city"]: s["weekly_category"] for s in (first, second)}
    text = data.get("paragraph")
    if data.get("categories") != expected:
        return None, f"AI categories {data.get('categories')} do not match {expected}."
    if not isinstance(text, str) or not text.strip() or "\n" in text.strip():
        return None, "The AI did not return one paragraph."
    rest = text
    for city, cat in expected.items():
        sentence = f"{city} is in the {cat} category."
        if sentence not in text:
            return None, f"Required sentence is missing: {sentence}"
        rest = rest.replace(sentence, " ")
    if CATEGORY_RE.search(rest):
        return None, "A category word appears outside the required sentences."
    return text.strip(), None


def generate(client, prompt, payload, checker, *stats):
    """Call Groq, parse the JSON and validate it. Returns text or None."""
    try:
        with st.spinner("Writing..."):
            reply = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": "DATA: " + json.dumps(payload)},
                ],
                temperature=0.3,
                reasoning_effort="low",
                max_completion_tokens=2000,  # includes the model's reasoning tokens
            )
        content = (reply.choices[0].message.content or "").strip()
    except Exception as e:
        st.error(f"Groq API error: {e}")
        return None
    if not content:
        st.warning("The AI returned an empty answer. Please try again.")
        return None
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.I)
    try:
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("not a JSON object")
    except ValueError:
        st.error("Rejected: the AI returned invalid JSON.")
        return None
    text, problem = checker(data, *stats)
    if problem:
        st.error("Rejected: " + problem)
    return text


def get_api_key():
    load_dotenv()
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # no secrets.toml
        key = None
    return key or os.getenv("GROQ_API_KEY")


st.set_page_config(page_title="City Air Quality Report", layout="wide")
st.title("City Air Quality Report Generator")
api_key = get_api_key()
if not api_key:
    st.error("GROQ_API_KEY is missing. Add it to .env or Streamlit Secrets.")
    st.stop()

upload = st.file_uploader("Upload air_quality.csv", type="csv")
use_sample = st.checkbox("Use sample data")
if use_sample:
    if not os.path.exists(SAMPLE_PATH):
        st.error("Sample file not found. Run: python generate_data.py")
        st.stop()
    source, source_name = SAMPLE_PATH, "Synthetic sample data (data/air_quality.csv)"
    with open(SAMPLE_PATH, "rb") as f:
        file_id = hash(f.read())
elif upload:
    source, source_name = upload, f"Uploaded file: {upload.name}"
    file_id = hash(upload.getvalue())
else:
    st.session_state.pop("context", None)
    st.info("Upload a CSV or tick 'Use sample data'.")
    st.stop()

raw, df = load_data(source)
st.subheader("Data preview")
st.dataframe(raw)

city = st.selectbox("City", sorted(df["city"].unique()))
city_rows = df[df["city"] == city]
week = st.selectbox(
    "Week (Monday to Sunday)",
    sorted(city_rows["week"].unique()),
    format_func=lambda w: f"{pd.Timestamp(w):%d %b %Y} - {pd.Timestamp(w) + pd.Timedelta(days=6):%d %b %Y}",
)
context = (file_id, city, str(week))
if st.session_state.get("context") != context:
    st.session_state.context = context
    st.session_state.out = {}
out = st.session_state.out

week_rows = df[df["week"] == week]
stats = summarise(week_rows[week_rows["city"] == city])
days = stats["days_available"]
st.subheader(f"{city}: {stats['weekly_category']}")
st.write(f"Based on {days} of 7 days.")
labels = {"Average AQI": "avg_aqi", "PM2.5": "avg_pm25", "PM10": "avg_pm10", "NO2": "avg_no2"}
for column, (label, key) in zip(st.columns(4), labels.items()):
    column.metric(label, "No data" if stats[key] is None else stats[key])
for label, key in [("Best day", "best_day"), ("Worst day", "worst_day")]:
    st.write(f"{label}: {stats[key]['date']} (AQI {stats[key]['aqi']:g})")

st.subheader("All cities this week")
table = []
for _, rows in week_rows.groupby("city"):
    s = summarise(rows)
    for key in ["best_day", "worst_day"]:
        s[key] = f"{s[key]['date']} ({s[key]['aqi']:g})"
    table.append(s)
st.dataframe(pd.DataFrame(table), hide_index=True)
absent = sorted(set(df["city"]) - set(week_rows["city"]))
if absent:
    st.info("No data this week for: " + ", ".join(absent))

st.subheader(f"AQI trend: {city}")
st.altair_chart(trend_chart(city_rows))

st.subheader("AI writing")
client = Groq(api_key=api_key)
if st.button("Weekly public report"):
    out.pop("report", None)
    text = generate(client, REPORT_PROMPT, stats, check_report, stats)
    if text:
        out["report"] = text
if "report" in out:
    st.write(out["report"])

if st.button("3 precautions"):
    out.pop("precautions", None)
    payload = {k: stats[k] for k in ["city", "week_start", "week_end", "weekly_category", "days_available"]}
    text = generate(client, PRECAUTIONS_PROMPT, payload, check_precautions, stats)
    if text:
        out["precautions"] = text
if "precautions" in out:
    st.markdown(out["precautions"])

others = sorted(set(df["city"]) - {city})
other = st.selectbox("Compare with", others, disabled=not others)
other_stats = None
if not others:
    st.info("Comparison is disabled: the file has only one city.")
elif other in set(week_rows["city"]):
    other_stats = summarise(week_rows[week_rows["city"] == other])
else:
    st.warning(f"{other} has no data for this week.")
if out.get("compare_city") != other:
    out.pop("comparison", None)
if st.button("Compare two cities", disabled=other_stats is None):
    out.pop("comparison", None)
    text = generate(client, COMPARE_PROMPT, {"cities": [stats, other_stats]},
                    check_comparison, stats, other_stats)
    if text:
        out["comparison"], out["compare_city"] = text, other
if "comparison" in out:
    st.write(out["comparison"])

sections = [(t, out[k]) for t, k in [("WEEKLY REPORT", "report"), ("PRECAUTIONS", "precautions"),
                                     ("COMPARISON", "comparison")] if k in out]
if sections:
    footer = (f"Data source: {source_name}\nDate range: {stats['week_start']} to {stats['week_end']}\n"
              f"Days available for {city}: {days} of 7")
    if "comparison" in out:
        footer += f"\nDays available for {other}: {other_stats['days_available']} of 7"
    body = "\n\n".join(f"{title}\n{text}" for title, text in sections)
    st.download_button("Download report (.txt)", f"{body}\n\n{footer}\n",
                       file_name=f"{city}_{stats['week_start']}.txt")

st.divider()
st.caption("Responsible AI: Statistics and categories come from code. AI writes text only. "
           "Precautions are general, not medical advice. Review all AI output before use. "
           "Do not upload personal or confidential data.")
