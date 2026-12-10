import base64
import csv
import io
from datetime import datetime, timedelta, timezone
from html import escape

import streamlit as st

from railway_api import (
    search_station,
    correct_station_spelling,
    search_trains,
    get_train_route
)


# =========================================================
# PAGE CONFIGURATION
# =========================================================


LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#ff9a56"/><stop offset=".5" stop-color="#e8508a"/><stop offset="1" stop-color="#5b2a9d"/>
</linearGradient></defs>
<rect width="120" height="120" rx="30" fill="url(#g)"/>
<circle cx="60" cy="52" r="42" fill="#ffe29a"/>
<path d="M46 82L22 112M74 82l24 30M43 92h34M35 102h50M28 110h64" stroke="#fff" stroke-width="5" stroke-linecap="round" fill="none"/>
<rect x="34" y="18" width="52" height="66" rx="18" fill="#2a1650"/>
<rect x="42" y="32" width="36" height="22" rx="7" fill="#fff"/>
<rect x="51" y="23" width="18" height="4" rx="2" fill="#ffe29a"/>
<circle cx="46" cy="68" r="5" fill="#ffe29a"/><circle cx="74" cy="68" r="5" fill="#ffe29a"/>
</svg>
"""
LOGO = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.encode()).decode()

st.set_page_config(
    page_title="Rail Yatra",
    page_icon=LOGO,
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Indian Standard Time, so "Today" is correct even on a UTC server
IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()

POPULAR_ROUTES = [
    (("New Delhi", "NDLS"), ("Mumbai Central", "MMCT")),
    (("New Delhi", "NDLS"), ("Howrah Jn", "HWH")),
    (("MGR Chennai Central", "MAS"), ("KSR Bengaluru", "SBC")),
]

TIME_SLOTS = {
    "🌙 Night (00–06)": (0, 6),
    "🌅 Morning (06–12)": (6, 12),
    "☀️ Afternoon (12–18)": (12, 18),
    "🌆 Evening (18–24)": (18, 24),
}


# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&display=swap');

.stApp { background: linear-gradient(180deg, #fff1ea 0%, #fdf0f8 45%, #f1edff 100%);
         color: #2a1650; font-family: 'Poppins', sans-serif; }
.block-container { padding-top: 3.5rem; padding-bottom: 5rem; max-width: 940px; }
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] { display: none; }
header[data-testid="stHeader"] { background: transparent; border: none; box-shadow: none; }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stMainBlockContainer"],
[data-testid="stAppScrollToBottomContainer"] { outline: none !important; border: none !important; box-shadow: none !important; }
/* Streamlit's focus frame on the scrolling area (the line seen while scrolling) */
[data-testid="stMain"]:focus-visible::before,
[data-testid="stAppScrollToBottomContainer"]:focus-visible::before { content: none !important; display: none !important; }
.brand { display: flex; align-items: center; gap: 16px; margin-bottom: 4px; }
.brand img { width: 74px; height: 74px; filter: drop-shadow(0 6px 10px rgba(0,0,0,.25)); }
.stApp p, .stApp label, .stApp li, .stApp summary, div[data-testid="stMetricValue"] { color: #2a1650; }
h2, h3, h4 { font-family: 'Poppins', sans-serif !important; color: #2a1650 !important; }

.hero { background: url("SCENE") right bottom / cover no-repeat,
                    linear-gradient(120deg, #5b2a9d, #d6417f 55%, #ff9a56);
        border-radius: 28px; min-height: 245px; padding: 30px 32px;
        box-shadow: 0 18px 40px rgba(139, 47, 140, .28); margin-bottom: 18px; }
.hero h1 { font-family: 'Poppins', sans-serif; color: #fff; font-size: 44px; font-weight: 800; margin: 0; padding: 0; }
.stApp .hero p { color: #fff; margin: 2px 0 0; font-weight: 500; }

.st-key-page, .st-key-page > div { width: 100% !important; }
.st-key-page div[role="radiogroup"] { justify-content: center; gap: 4px; background: #fff; width: fit-content;
    margin: 0 auto; padding: 6px; border-radius: 40px; box-shadow: 0 6px 18px rgba(91, 42, 157, .12); }
.st-key-page label { border-radius: 30px; padding: 7px 20px; margin: 0; }
.st-key-page label > div:first-of-type:not(:has(p)), .st-key-page label > div > div:first-child:not(:has(p)) { display: none; }
.st-key-page label:has(input:checked) { background: linear-gradient(100deg, #7b3fc4, #e8508a); }
.st-key-page label:has(input:checked) p { color: #fff; font-weight: 600; }

div[data-testid="stTextInput"] input, div[data-testid="stDateInput"] input {
    min-height: 46px; background: #fff; color: #2a1650; -webkit-text-fill-color: #2a1650; caret-color: #2a1650; }
div[data-testid="stTextInput"] input::placeholder { color: #8b7a9f; -webkit-text-fill-color: #8b7a9f; opacity: 1; }
div[data-testid="InputInstructions"] { display: none; }
.day-label { font-size: 14px; margin-bottom: 6px; }
.day-box { background: #fff; color: #7b2d8e; border: 1px solid #edd5ee; border-radius: 12px;
           min-height: 42px; display: flex; align-items: center; justify-content: center; font-weight: 700; }

.stButton button, .stDownloadButton button { background: #fff; color: #7b2d8e; border: 1px solid #edd5ee;
    border-radius: 30px; min-height: 44px; box-shadow: 0 4px 12px rgba(91, 42, 157, .10); transition: .15s; }
.stButton button p, .stDownloadButton button p { color: inherit; font-weight: 600; }
.stButton button:hover, .stDownloadButton button:hover { transform: translateY(-2px); color: #d6417f; border-color: #e8508a; }
.stButton button[kind="primary"], .stButton button[kind="primary"]:hover {
    background: linear-gradient(100deg, #7b3fc4, #e8508a 60%, #ff9a56); color: #fff; border: none; }

div[data-testid="stExpander"] details, div[data-testid="stMetric"] {
    background: #fff; border: none; border-radius: 18px; box-shadow: 0 6px 18px rgba(91, 42, 157, .09); }
div[data-testid="stMetric"] { padding: 14px 18px; border-bottom: 4px solid #e8508a; }

/* Train card */
.ticket { background: #fff; border-radius: 22px; overflow: hidden; margin-top: 20px;
          box-shadow: 0 10px 26px rgba(91, 42, 157, .14); }
.stub { background: linear-gradient(100deg, #5b2a9d, #d6417f); padding: 8px 20px; display: flex; gap: 8px; align-items: center; }
.stub span, .stub b { color: #fff; font-size: 13px; }
.body { padding: 14px 20px 18px; }
.train-name { font-size: 19px; font-weight: 700; }
.badge { background: #fff0c7; color: #8a5300; border-radius: 20px; padding: 3px 11px;
         font-size: 12px; font-weight: 600; margin-left: 8px; white-space: nowrap; }
.journey { display: flex; align-items: center; gap: 14px; margin-top: 10px; }
.time { font-size: 30px; font-weight: 700; color: #5b2a9d; }
.place { font-size: 13px; color: #7d6a94; }
.end { text-align: right; }
.track { flex: 1; text-align: center; font-size: 12px; color: #7d6a94;
         border-bottom: 3px dotted #e8508a; padding-bottom: 4px; }

.info { margin-top: 14px; border-top: 1px solid #f3e6f4; padding-top: 10px; font-size: 14px; }
.info div { background: #fbf3fb; border-radius: 12px; padding: 10px 14px; line-height: 1.8; }

/* Route */
.board { background: #fff; border-radius: 20px; padding: 10px 18px; margin: 10px 0 16px;
         box-shadow: 0 8px 22px rgba(91, 42, 157, .10); overflow-x: auto; }
.row { display: grid; grid-template-columns: 1fr 74px 74px; gap: 8px; padding: 11px 8px;
       border-bottom: 1px solid #f3e6f4; font-size: 14px; }
.row.head { color: #9a88b0; font-size: 12px; font-weight: 600; }
.row.key { background: #fdebf4; border-radius: 12px; color: #b4286a; font-weight: 600; }

.footer { text-align: center; color: #7d6a94; padding: 28px; font-size: 13px; }
@media (max-width: 640px) {
    .hero { padding: 22px 20px; min-height: 230px; }
    .hero h1 { font-size: 31px; }
    .time { font-size: 23px; }
}
</style>
""".replace("SCENE", "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%20900%20170%22%20preserveAspectRatio%3D%22xMaxYMax%20slice%22%3E%3Ccircle%20cx%3D%22760%22%20cy%3D%2262%22%20r%3D%2238%22%20fill%3D%22%23ffe29a%22%20opacity%3D%22.9%22/%3E%3Cpath%20d%3D%22M0%20170V125Q130%2070%20270%20128T560%20112T900%20104V170Z%22%20fill%3D%22%237b2d8e%22%20opacity%3D%22.45%22/%3E%3Crect%20x%3D%22380%22%20y%3D%22120%22%20width%3D%22100%22%20height%3D%2232%22%20rx%3D%227%22%20fill%3D%22%232a1650%22/%3E%3Crect%20x%3D%22486%22%20y%3D%22120%22%20width%3D%22100%22%20height%3D%2232%22%20rx%3D%227%22%20fill%3D%22%232a1650%22/%3E%3Crect%20x%3D%22592%22%20y%3D%22120%22%20width%3D%22100%22%20height%3D%2232%22%20rx%3D%227%22%20fill%3D%22%232a1650%22/%3E%3Cpath%20d%3D%22M698%20120h48q32%206%2038%2032h-86z%22%20fill%3D%22%232a1650%22/%3E%3Crect%20x%3D%22393%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22421%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22449%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22499%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22527%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22555%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22605%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22633%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22661%22%20y%3D%22128%22%20width%3D%2216%22%20height%3D%2211%22%20rx%3D%223%22%20fill%3D%22%23ffe29a%22/%3E%3Crect%20x%3D%22722%22%20y%3D%22127%22%20width%3D%2222%22%20height%3D%2212%22%20rx%3D%224%22%20fill%3D%22%23ffe29a%22/%3E%3Ccircle%20cx%3D%22398%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22433%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22468%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22503%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22538%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22573%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22608%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22643%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22678%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22713%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Ccircle%20cx%3D%22748%22%20cy%3D%22154%22%20r%3D%226%22%20fill%3D%22%232a1650%22/%3E%3Crect%20y%3D%22160%22%20width%3D%22900%22%20height%3D%2210%22%20fill%3D%22%232a1650%22/%3E%3C/svg%3E"), unsafe_allow_html=True)


theme = getattr(st.context, "theme", None)

if getattr(theme, "type", None) == "dark":
    st.markdown("""
<style>
.stApp { background: linear-gradient(180deg, #160f26 0%, #1b1130 50%, #120d22 100%); color: #f4eefc; }
.stApp p, .stApp label, .stApp li, .stApp summary, div[data-testid="stMetricValue"],
.stApp h2, .stApp h3, .stApp h4, .train-name { color: #f4eefc !important; }
.stApp .hero p, .st-key-page label:has(input:checked) p { color: #fff !important; }
.stApp .stButton button p, .stApp .stDownloadButton button p { color: inherit !important; }

.st-key-page div[role="radiogroup"], .ticket, .board, .day-box,
div[data-testid="stExpander"] details, div[data-testid="stMetric"] { background: #251a3d; }
.stButton button, .stDownloadButton button { background: #251a3d; color: #f0b6ff; border-color: #5a427f; }
.stButton button:hover, .stDownloadButton button:hover { color: #ff9ac4; }
div[data-testid="stTextInput"] input, div[data-testid="stDateInput"] input {
    background: #251a3d; color: #fff; -webkit-text-fill-color: #fff; caret-color: #fff; }
div[data-testid="stTextInput"] input::placeholder { color: #b3a3cc; -webkit-text-fill-color: #b3a3cc; }
.day-box { color: #f0b6ff; border-color: #5a427f; }
.time { color: #d9a8ff; }
.place, .track, .row.head, .footer { color: #b3a3cc; }
.info, .row { border-color: #3d2d5c; }
.info div { background: #31224f; }
.row.key { background: #4a2350; color: #ffb3d1; }
</style>
""", unsafe_allow_html=True)


# =========================================================
# SESSION STATE
# =========================================================

default_values = {
    "train_results": [],
    "route_cache": {},
    "searched": False,
    "from_last_query": "",
    "to_last_query": "",
    "from_corrected_candidates": [],
    "to_corrected_candidates": [],
    "from_selected": None,
    "to_selected": None,
    "from_input": "",
    "to_input": "",
    "journey_date": TODAY,
    "active_route_train": None,
    "from_code": None,
    "to_code": None,
    "searched_date": None,
    "page": "Train Search"
}

for key, value in default_values.items():
    if key not in st.session_state:
        st.session_state[key] = value

# Streamlit drops a widget's value when its page is not shown.
# Re-assigning keeps the journey when you switch pages.
for key in ["from_input", "to_input", "journey_date"]:
    st.session_state[key] = st.session_state[key]

if st.session_state.journey_date < TODAY:
    st.session_state.journey_date = TODAY


# =========================================================
# HELPERS
# =========================================================

def as_dict(value):
    return value if isinstance(value, dict) else {}


def get_duration(item):
    duration = item.get("duration", 0)
    return int(duration) if isinstance(duration, (int, float)) else 0


def format_duration(minutes):
    return f"{minutes // 60}h {minutes % 60}m" if minutes else "N/A"


def minutes_of_day(value):
    """Turn 'HH:MM' into minutes after midnight, or None."""
    try:
        hours, minutes = str(value).split(":")[:2]
        return int(hours) * 60 + int(minutes)
    except ValueError:
        return None


def departure_minutes(item):
    return minutes_of_day(as_dict(item.get("from")).get("departure"))


def running_days_text(train):
    days = train.get("runDays", [])
    if isinstance(days, list):
        days = ", ".join(str(day) for day in days)
    return str(days or "N/A")


def results_csv(trains):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Number", "Name", "Departure", "Arrival",
                     "Duration", "Distance (km)", "Running Days"])

    for item in trains:
        train = as_dict(item.get("train"))
        writer.writerow([
            train.get("number", ""),
            train.get("name", ""),
            as_dict(item.get("from")).get("departure", ""),
            as_dict(item.get("to")).get("arrival", ""),
            format_duration(get_duration(item)),
            item.get("distance", ""),
            running_days_text(train),
        ])

    return buffer.getvalue()


# =========================================================
# CALLBACKS
# =========================================================

def set_station(prefix, station):
    text = f"{station['name']} ({station['code']})" if station else ""

    st.session_state[f"{prefix}_selected"] = station
    st.session_state[f"{prefix}_input"] = text
    st.session_state[f"{prefix}_last_query"] = text
    st.session_state[f"{prefix}_corrected_candidates"] = []


def swap_stations_callback():
    from_station = st.session_state.from_selected
    to_station = st.session_state.to_selected

    set_station("from", to_station)
    set_station("to", from_station)


def popular_route_callback(source, destination):
    set_station("from", {"name": source[0], "code": source[1]})
    set_station("to", {"name": destination[0], "code": destination[1]})


def toggle_more_callback(train_number):
    info = st.session_state.route_cache[train_number]
    info["show_more"] = not info["show_more"]


def hide_route_callback(train_number):
    st.session_state.route_cache[train_number]["show_route"] = False
    st.session_state.active_route_train = None


# =========================================================
# HERO HEADER
# =========================================================

st.markdown("""
<div class="hero">
    <div class="brand"><img src="LOGO_SRC" alt="Rail Yatra logo"><h1>Rail Yatra</h1></div>
    <p><b>Har yatra, aasaan yatra</b></p>
    <p>Plan your journey, discover trains and explore railway routes.</p>
</div>
""".replace("LOGO_SRC", LOGO), unsafe_allow_html=True)

page = st.radio(
    "Navigation",
    ["Train Search", "My Journey", "About"],
    key="page",
    horizontal=True,
    label_visibility="collapsed"
)


# =========================================================
# SMART STATION INPUT
# =========================================================

@st.cache_data(ttl=300, show_spinner=False)
def cached_station_search(station_name):
    return search_station(station_name)


def station_input(label, prefix, placeholder):
    last_query_key = f"{prefix}_last_query"
    corrected_key = f"{prefix}_corrected_candidates"
    selected_key = f"{prefix}_selected"

    st.markdown(f"**{label}**")

    station_name = st.text_input(
        label,
        placeholder=placeholder,
        key=f"{prefix}_input",
        label_visibility="collapsed"
    )

    query = station_name.strip()
    selected = st.session_state[selected_key]

    if selected and query == f"{selected['name']} ({selected['code']})":
        st.caption(f"✅ Selected: {selected['code']}")
        return selected

    if query != st.session_state[last_query_key]:
        st.session_state[last_query_key] = query
        st.session_state[selected_key] = None
        st.session_state[corrected_key] = []

    if len(query) < 2:
        st.session_state[selected_key] = None
        st.caption("Type at least 2 letters to find stations.")
        return None

    with st.spinner("Finding stations..."):
        result = cached_station_search(query)

    candidates = []

    if isinstance(result, dict) and result.get("success"):
        data = result.get("data", [])

        if isinstance(data, list):
            candidates = [
                station for station in data
                if isinstance(station, dict)
                and station.get("name")
                and station.get("code")
            ]

    if candidates:
        st.session_state[corrected_key] = []
    else:
        candidates = st.session_state[corrected_key]

        if not candidates:
            st.info("No direct station match found.")

            if st.button("✨ Correct spelling with AI",
                         key=f"correct_{prefix}",
                         use_container_width=True):

                with st.spinner("Checking station spelling..."):
                    corrected = correct_station_spelling(query)

                if corrected:
                    st.session_state[corrected_key] = corrected
                    st.rerun()
                else:
                    st.warning("No verified station suggestion found.")

    if candidates:
        st.caption("Select your station:")
        cols = st.columns(2)

        for i, station in enumerate(candidates):
            cols[i % 2].button(
                f"📍 {station['name']} ({station['code']})",
                key=f"{prefix}_station_{i}_{station['code']}",
                on_click=set_station,
                args=(prefix, station),
                use_container_width=True
            )

    return st.session_state[selected_key]


# =========================================================
# ROUTE DISPLAY
# =========================================================

def display_route(train_number, route_info, card_index):
    route = route_info["route"]
    source_code = st.session_state.from_code
    destination_code = st.session_state.to_code

    st.markdown("### 🛤️ Journey Route")

    source_index = None
    destination_index = None

    for i, stop in enumerate(route):
        code = as_dict(as_dict(stop).get("station")).get("code")

        if code == source_code:
            source_index = i
        if code == destination_code:
            destination_index = i

    if source_index is None or destination_index is None:
        st.warning("Could not match your journey stations with this train's route.")
        return

    if source_index > destination_index:
        st.warning("Invalid route order.")
        return

    end = len(route) if route_info["show_more"] else destination_index + 1
    filtered_route = []

    for stop in route[source_index:end]:
        if not isinstance(stop, dict):
            continue

        code = as_dict(stop.get("station")).get("code")
        is_halt = True

        for key in ["isHalt", "is_halt", "hasStoppage", "has_stoppage"]:
            if key in stop:
                value = stop[key]

                if isinstance(value, str):
                    is_halt = value.strip().lower() in ["true", "yes", "1"]
                else:
                    is_halt = bool(value)
                break

        if is_halt or code in [source_code, destination_code]:
            filtered_route.append(stop)

    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("Stations Shown", len(filtered_route))
    metric2.metric("From", source_code)
    metric3.metric("To", destination_code)

    rows = ['<div class="row head"><span>Station</span>'
            '<span>Arrives</span><span>Departs</span></div>']

    for stop in filtered_route:
        station = as_dict(stop.get("station"))
        code = station.get("code", "N/A")
        css, tag = "row", ""

        if code == source_code:
            css, tag = "row key", "▶ "
        elif code == destination_code:
            css, tag = "row key", "■ "

        rows.append(
            f'<div class="{css}">'
            f'<span>{tag}{escape(str(station.get("name", "Unknown")))} '
            f'({escape(str(code))})</span>'
            f'<span>{escape(str(stop.get("arrival") or "—"))}</span>'
            f'<span>{escape(str(stop.get("departure") or "—"))}</span>'
            f'</div>'
        )

    st.markdown(f'<div class="board">{"".join(rows)}</div>',
                unsafe_allow_html=True)

    if destination_index < len(route) - 1:
        st.button(
            "Show Only My Journey ↑" if route_info["show_more"]
            else "View More Stations ↓",
            key=f"more_{train_number}_{card_index}",
            on_click=toggle_more_callback,
            args=(train_number,)
        )


def toggle_route(train_number):
    """Show or hide a train route, fetching it the first time."""
    cache = st.session_state.route_cache

    if cache.get(train_number, {}).get("show_route"):
        hide_route_callback(train_number)
        st.rerun()

    if not train_number:
        st.error("Train number unavailable.")
        return

    if train_number not in cache:
        with st.spinner("Loading train route..."):
            result = get_train_route(train_number)

        if not (isinstance(result, dict) and result.get("success")):
            st.error("Could not load train route.")
            st.json(result)
            return

        route = as_dict(result.get("data")).get("route", [])

        if not (isinstance(route, list) and route):
            st.warning("Route data is empty or unavailable.")
            return

        cache[train_number] = {"route": route, "show_more": False}

    for info in cache.values():
        info["show_route"] = False

    cache[train_number]["show_route"] = True
    st.session_state.active_route_train = train_number
    st.rerun()


# =========================================================
# TRAIN CARD
# =========================================================

def train_card(index, item, fastest):
    train = as_dict(item.get("train"))
    from_info = as_dict(item.get("from"))
    to_info = as_dict(item.get("to"))

    train_number = str(train.get("number", ""))
    duration = get_duration(item)

    def safe(value):
        return escape(str(value))

    fast_badge = (
        '<span class="badge">⚡ Fastest</span>'
        if fastest and duration == fastest else ""
    )

    with st.container():
        st.markdown(
            f'<div class="ticket">'
            f'<div class="stub"><span>TRAIN NO.</span><b>{safe(train_number)}</b></div>'
            f'<div class="body">'
            f'<span class="train-name">{safe(train.get("name", "Unknown Train"))}</span>{fast_badge}'
            f'<div class="journey">'
            f'<div><div class="time">{safe(from_info.get("departure", "N/A"))}</div>'
            f'<div class="place">{safe(from_info.get("name", ""))}</div></div>'
            f'<div class="track">{format_duration(duration)}</div>'
            f'<div class="end"><div class="time">{safe(to_info.get("arrival", "N/A"))}</div>'
            f'<div class="place">{safe(to_info.get("name", ""))}</div></div>'
            f'</div>'
            f'<div class="info">'
            f'<div><b>Distance:</b> {safe(item.get("distance", "N/A"))} km<br>'
            f'<b>Running Days:</b> {safe(running_days_text(train))}</div></div>'
            f'</div></div>',
            unsafe_allow_html=True
        )

        is_open = st.session_state.route_cache.get(
            train_number, {}
        ).get("show_route", False)

        if st.button(
            "Hide Train Route" if is_open else "🛤️ View Train Route",
            key=f"route_{train_number}_{index}",
            use_container_width=True
        ):
            toggle_route(train_number)

        if is_open:
            display_route(
                train_number,
                st.session_state.route_cache[train_number],
                index
            )


# =========================================================
# TRAIN SEARCH PAGE
# =========================================================

if page == "Train Search":

    st.caption("⚡ Popular routes")

    for col, (source, destination) in zip(
        st.columns(len(POPULAR_ROUTES)), POPULAR_ROUTES
    ):
        col.button(
            f"{source[0]} → {destination[0]}",
            key=f"popular_{source[1]}_{destination[1]}",
            on_click=popular_route_callback,
            args=(source, destination),
            use_container_width=True
        )

    with st.container(border=True):
        st.markdown("### 📍 Journey Details")

        col1, swap_col, col2 = st.columns([5, 1, 5])

        with col1:
            station_input("FROM STATION", "from", "Enter starting station...")

        with swap_col:
            st.markdown("<div style='height: 28px'></div>",
                        unsafe_allow_html=True)
            st.button(
                "⇄",
                help="Swap starting station and destination",
                key="swap_stations",
                on_click=swap_stations_callback,
                use_container_width=True
            )

        with col2:
            station_input("TO STATION", "to", "Enter destination station...")

        st.divider()

        date_col, day_col, button_col = st.columns([3, 2, 2])

        with date_col:
            journey_date = st.date_input(
                "📅 Journey Date",
                key="journey_date",
                min_value=TODAY
            )

        with day_col:
            st.markdown(
                f'<div class="day-label">Day</div>'
                f'<div class="day-box">{journey_date:%A}</div>',
                unsafe_allow_html=True
            )

        with button_col:
            st.markdown("<div style='height: 28px'></div>",
                        unsafe_allow_html=True)
            search_clicked = st.button(
                "🔍 Search Trains",
                type="primary",
                use_container_width=True
            )

    if search_clicked:
        from_station = st.session_state.from_selected
        to_station = st.session_state.to_selected

        if not from_station:
            st.warning("Please select your starting station.")

        elif not to_station:
            st.warning("Please select your destination station.")

        elif from_station["code"] == to_station["code"]:
            st.error("Source and destination cannot be the same.")

        else:
            with st.spinner("Searching available trains..."):
                result = search_trains(
                    from_station["code"],
                    to_station["code"],
                    str(journey_date)
                )

            if not isinstance(result, dict) or not result.get("success"):
                st.error("Unable to fetch trains.")
                st.json(result)

            else:
                data = result.get("data", [])

                if isinstance(data, dict):
                    data = data.get("trains", [])

                if not isinstance(data, list):
                    data = []

                st.session_state.train_results = [
                    item for item in data if isinstance(item, dict)
                ]
                st.session_state.route_cache = {}
                st.session_state.active_route_train = None
                st.session_state.from_code = from_station["code"]
                st.session_state.to_code = to_station["code"]
                st.session_state.searched_date = journey_date
                st.session_state.searched = True

                st.toast("Train search completed!", icon="🚆")

    # -----------------------------------------------------
    # RESULTS
    # -----------------------------------------------------

    if st.session_state.searched:
        trains = st.session_state.train_results

        st.markdown("## 🚆 Available Trains")
        st.caption(
            f"{st.session_state.from_code} → {st.session_state.to_code} · "
            f"{st.session_state.searched_date:%A, %d %b %Y}"
        )

        if not trains:
            st.info("No trains found for this route and date.")

        else:
            durations = [d for d in map(get_duration, trains) if d > 0]
            departures = [
                (departure_minutes(item),
                 as_dict(item.get("from")).get("departure"))
                for item in trains
                if departure_minutes(item) is not None
            ]
            fastest = min(durations) if durations else 0

            m1, m2, m3 = st.columns(3)
            m1.metric("Trains Found", len(trains))
            m2.metric("Fastest Journey", format_duration(fastest))
            m3.metric("Earliest Departure",
                      min(departures)[1] if departures else "N/A")

            sort_col, filter_col = st.columns([1, 2])

            sort_by = sort_col.selectbox(
                "Sort by",
                ["Departure time", "Shortest duration", "Train name"]
            )
            slots = filter_col.multiselect(
                "Departure time",
                list(TIME_SLOTS),
                placeholder="Any time"
            )

            shown = trains

            if slots:
                shown = [
                    item for item in trains
                    if departure_minutes(item) is not None
                    and any(
                        TIME_SLOTS[s][0] * 60
                        <= departure_minutes(item)
                        < TIME_SLOTS[s][1] * 60
                        for s in slots
                    )
                ]

            def sort_key(item):
                if sort_by == "Shortest duration":
                    return get_duration(item) or float("inf")

                if sort_by == "Train name":
                    return str(as_dict(item.get("train")).get("name", ""))

                minutes = departure_minutes(item)
                return float("inf") if minutes is None else minutes

            shown = sorted(shown, key=sort_key)

            if not shown:
                st.info("No trains match this time filter.")

            else:
                st.download_button(
                    f"⬇️ Download {len(shown)} train(s) as CSV",
                    results_csv(shown),
                    file_name="rail_yatra_trains.csv",
                    mime="text/csv"
                )

                for index, item in enumerate(shown):
                    train_card(index, item, fastest)


# =========================================================
# MY JOURNEY PAGE
# =========================================================

elif page == "My Journey":

    st.markdown("## 🧳 My Journey")

    from_station = st.session_state.from_selected
    to_station = st.session_state.to_selected

    if from_station and to_station:
        col1, col2 = st.columns(2)
        col1.metric("Starting Station", from_station["name"])
        col1.caption(f"Station Code: {from_station['code']}")
        col2.metric("Destination", to_station["name"])
        col2.caption(f"Station Code: {to_station['code']}")

        days_left = (st.session_state.journey_date - TODAY).days
        countdown = {0: "Today", 1: "Tomorrow"}.get(
            days_left, f"In {days_left} days"
        )
        st.write(
            f"📅 **Journey Date:** "
            f"{st.session_state.journey_date:%A, %d %b %Y} ({countdown})"
        )

        active = st.session_state.active_route_train
        info = st.session_state.route_cache.get(active, {})

        if active and info.get("show_route"):
            st.divider()
            display_route(active, info, "journey")
        else:
            st.info("No train route is currently open. "
                    "Go to Train Search and select View Train Route.")

    else:
        st.info("Your journey has not been selected yet. "
                "Go to Train Search to choose your stations.")


# =========================================================
# ABOUT PAGE
# =========================================================

else:

    st.markdown("## ℹ️ About Rail Yatra")
    st.write("Rail Yatra is a smart Indian railway assistant that helps "
             "users search trains between stations and explore train routes.")

    features = [
        ("🔎 Smart Station Search",
         "Search stations by name and pick from suggestions."),
        ("✨ AI Spelling Correction",
         "Get suggestions when a station name does not match directly."),
        ("🚆 Train Search",
         "Find, sort and filter trains for your journey date."),
        ("🛤️ Route Exploration",
         "Explore a train's stations, including those past your destination."),
    ]
    cols = st.columns(2)

    for i, (title, text) in enumerate(features):
        with cols[i % 2].container(border=True):
            st.markdown(f"### {title}")
            st.write(text)

    st.markdown("### 🧰 Technologies Used")
    st.write("Python • Streamlit • RailRadar API • Gemini AI")
    st.caption("Train and route information depends on the connected API.")


# =========================================================
# FLOATING HIDE ROUTE BUTTON
# =========================================================

active_train = st.session_state.active_route_train

if (
    active_train
    and st.session_state.route_cache.get(active_train, {}).get("show_route")
):
    st.markdown("""
    <style>
    div.st-key-floating_hide_route {
        position: fixed;
        bottom: 80px;
        right: 24px;
        width: auto !important;
        z-index: 999999;
    }
    div.st-key-floating_hide_route button {
        background: linear-gradient(135deg, #7b3fc4, #e8508a) !important;
        color: white !important;
        border: 2px solid white !important;
        padding: 10px 22px;
        box-shadow: 0 8px 22px rgba(123, 63, 196, 0.45);
    }
    </style>
    """, unsafe_allow_html=True)

    st.button(
        "▲ Close Route",
        key="floating_hide_route",
        help="Hide the currently open train route",
        on_click=hide_route_callback,
        args=(active_train,)
    )


# =========================================================
# FOOTER
# =========================================================

st.markdown("""
<div class="footer">
    🚆 Rail Yatra | Powered by RailRadar API<br>
    Smart Railway Search Assistant
</div>
""", unsafe_allow_html=True)