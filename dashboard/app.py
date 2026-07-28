"""
SkyLane — Defense ISR & Resupply operations dashboard (Streamlit).

Reads directly from the DuckDB warehouse and computes everything from the raw.*
tables, so it works WITHOUT running dbt. Non-weapons scope: surveillance,
logistics, and airspace deconfliction only.

Run:
    streamlit run dashboard/app.py
"""
import os
import duckdb
import pandas as pd
import altair as alt
import streamlit as st

WH = os.getenv("WAREHOUSE_PATH", "./warehouse/skylane.duckdb")

st.set_page_config(page_title="SkyLane Ops", layout="wide", page_icon="🛩")

@st.cache_data(ttl=30)
def q(sql: str) -> pd.DataFrame:
    con = duckdb.connect(WH, read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()

def table_exists(name: str) -> bool:
    try:
        q(f"SELECT 1 FROM {name} LIMIT 1"); return True
    except Exception:
        return False

st.title("🛩 SkyLane — ISR & Resupply Operations")
st.caption("Simulated, non-weapons: surveillance, logistics resupply, and 3D airspace deconfliction.")

if not table_exists("raw.telemetry"):
    st.error("No data in the warehouse yet. Run the pipeline first:\n\n"
             "`python simulation/simulate_stream.py` → `python spark/deconflict.py` → "
             "`python ingestion/load_to_warehouse.py` → `python ml/predict.py`")
    st.stop()

# ---------------- KPIs ----------------
sorties = q("""
    SELECT mission_id, any_value("role") AS "role", any_value(priority) priority,
           round((max(t_s)-min(t_s))/60.0,1) dur_min,
           sum(CASE WHEN phase='ORBIT' THEN 1 ELSE 0 END)*5/60.0 coverage_min,
           max(CASE WHEN phase='DELIVER' THEN 1 ELSE 0 END) delivered
    FROM raw.telemetry GROUP BY mission_id""")
n_conf = q("SELECT count(*) c FROM raw.conflicts")["c"][0] if table_exists("raw.conflicts") else 0
isr = sorties[sorties.role == "ISR"]; log = sorties[sorties.role == "LOG"]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total sorties", len(sorties))
c2.metric("ISR sorties", len(isr))
c3.metric("Resupply deliveries", int(log.delivered.sum()))
c4.metric("Avg ISR on-station", f"{isr.coverage_min.mean():.1f} min")
c5.metric("Deconfliction events", int(n_conf))

st.divider()
left, right = st.columns(2)

# ---------------- Airspace heatmap ----------------
with left:
    st.subheader("Airspace occupancy")
    heat = q("""
        SELECT cast(x_m/500 AS int) grid_x, cast(y_m/500 AS int) grid_y,
               count(DISTINCT asset_id) assets
        FROM raw.telemetry GROUP BY 1,2""")
    chart = alt.Chart(heat).mark_rect().encode(
        x=alt.X("grid_x:O", title="grid X (500 m)"),
        y=alt.Y("grid_y:O", title="grid Y (500 m)", sort="descending"),
        color=alt.Color("assets:Q", title="assets", scale=alt.Scale(scheme="turbo")),
        tooltip=["grid_x", "grid_y", "assets"],
    ).properties(height=340)
    st.altair_chart(chart, use_container_width=True)
    st.caption("Brightest cells are the most contested airspace (near the forward base / AOIs).")

# ---------------- Conflicts ----------------
with right:
    st.subheader("Loss-of-separation events & resolutions")
    if n_conf and table_exists("raw.resolutions"):
        conf = q("""
            SELECT c.conflict_id, c.t_s, c.asset_id_a, c.priority_a,
                   c.asset_id_b, c.priority_b, c.h_sep_m, c.v_sep_m,
                   r.asset_to_move, r.action
            FROM raw.conflicts c LEFT JOIN raw.resolutions r USING (conflict_id)
            ORDER BY c.t_s""")
        tl = alt.Chart(conf).mark_circle(size=140).encode(
            x=alt.X("t_s:Q", title="mission time (s)"),
            y=alt.Y("h_sep_m:Q", title="horizontal separation (m)"),
            color=alt.Color("action:N", title="resolution"),
            tooltip=list(conf.columns),
        ).properties(height=200)
        st.altair_chart(tl, use_container_width=True)
        st.dataframe(conf[["conflict_id","asset_id_a","priority_a","asset_id_b",
                           "priority_b","asset_to_move","action"]],
                     use_container_width=True, hide_index=True)
    else:
        st.info("No conflicts recorded. Run `python spark/deconflict.py`.")

st.divider()

# ---------------- Incident model ----------------
st.subheader("Incident classifier (your fine-tuned LLM)")
if table_exists("raw.incident_predictions"):
    m1, m2 = st.columns([1, 1])
    with m1:
        dist = q("""SELECT predicted_category category, count(*) n
                    FROM raw.incident_predictions GROUP BY 1 ORDER BY 2 DESC""")
        st.altair_chart(
            alt.Chart(dist).mark_bar().encode(
                x=alt.X("n:Q", title="incidents"),
                y=alt.Y("category:N", sort="-x", title=None),
                tooltip=["category","n"]).properties(height=260),
            use_container_width=True)
        st.caption("Predicted incident categories across all logs.")
    with m2:
        # confusion of model predictions vs recorded labels (all logs)
        cm = q("""SELECT i.category AS actual, p.predicted_category AS predicted, count(*) n
                  FROM raw.incidents i JOIN raw.incident_predictions p USING (incident_id)
                  GROUP BY 1,2""")
        st.altair_chart(
            alt.Chart(cm).mark_rect().encode(
                x=alt.X("predicted:N", title="predicted"),
                y=alt.Y("actual:N", title="recorded label"),
                color=alt.Color("n:Q", scale=alt.Scale(scheme="blues"), title="count"),
                tooltip=["actual","predicted","n"]).properties(height=260),
            use_container_width=True)
        st.caption("Predictions vs recorded labels (diagonal = agreement).")
else:
    st.info("No predictions yet. Run `python ml/predict.py` (optionally train first).")

st.divider()

# ---------------- Briefings feed ----------------
st.subheader("Auto-generated mission briefings")
if table_exists("raw.mission_briefings"):
    br = q("SELECT mission_id, role, briefing FROM raw.mission_briefings")
    role = st.radio("Filter", ["All", "ISR", "LOG"], horizontal=True)
    if role != "All":
        br = br[br.role == role]
    for _, r in br.iterrows():
        icon = "🛰" if r.role == "ISR" else "📦"
        with st.container(border=True):
            st.markdown(f"{icon} **{r.mission_id}** — {r.briefing}")
else:
    st.info("No briefings yet. Run `python ml/predict.py`.")