# 🛩 SkyLane — Keeping a Fleet of Drones Safe, Coordinated, and Understood

**SkyLane is a control-room system for a fleet of drones doing two jobs at once —
keeping watch over an area (surveillance) and delivering supplies — while making
sure they never collide and their operators always know what's going on.**

> Everything here is a safe, made-up simulation for learning and demonstration.
> It's about surveillance, delivery, and traffic safety — **not weapons**.

---

## The problem it solves

Picture dozens of drones in the sky at the same time. Some circle an area to keep
watch; others rush medical supplies from a base to where they're needed. Two things
quickly get hard:

1. **They can get too close to each other.** When everyone shares the same airspace,
   two drones can drift into a near-miss.
2. **Operators drown in information.** Every drone constantly reports its position,
   battery, signal strength, and any problems. No human can watch 60 live feeds and
   thousands of status notes at once.

SkyLane handles both — automatically.

---

## What SkyLane does (in plain English)

**1. It watches every drone, live.**
Like an air-traffic-control screen, it tracks where each drone is, how much battery
it has left, and whether its signal is strong.

**2. It prevents close calls.**
The moment two drones get too near, SkyLane notices and tells the *less important* one
to move up or down — so an **urgent medical delivery keeps its path** while a routine
supply run steps aside. (In the demo it caught **7 near-misses and resolved every one**.)

**3. It reads and sorts every problem report.**
Drones report issues in plain sentences ("lost GPS over the ridge," "battery running
low"). SkyLane's own trained AI reads each one and files it into the right category —
like an assistant sorting your inbox — so operators can spot patterns instantly.

**4. It writes a one-line summary for every mission.**
Instead of scrolling through logs, a commander reads a single briefing per drone: what
it did, whether the delivery arrived, how much battery was left, and any *real* warnings.

**5. It shows everything on a live dashboard.**
One screen: the fleet's key numbers, a heat-map of the busiest airspace, the list of
close calls and how they were solved, and the full feed of mission briefings.

---

## A real example from the dashboard

> 📦 **M013 — Medical resupply (URGENT): DELIVERED** in 6.3 minutes, 92.7% battery left.

That one line tells an operator the most important delivery of the day arrived safely,
quickly, and with power to spare — no log-reading required.

---

## Who would use something like this

- **Drone operations centers** managing a large fleet that has to stay coordinated and safe.
- **Disaster-relief and medical-delivery teams** (in the spirit of services like Zipline),
  where an urgent delivery must always take priority over routine traffic.
- **Any large drone operation** — parcel delivery, farm monitoring, infrastructure
  inspection — because the same three ideas (avoid collisions, understand the fleet,
  summarize what happened) apply everywhere.

---

## What you see on the dashboard

- **Fleet snapshot** — total flights, surveillance vs. delivery, deliveries completed,
  and close calls caught.
- **Airspace heat-map** — the brighter the area, the more crowded it was; great for
  spotting bottlenecks.
- **Close-call log** — every time two drones got too near, and the exact instruction
  given to keep them apart.
- **AI incident sorter** — how the trained model categorized thousands of problem
  reports, and how accurate it was.
- **Mission briefings** — a plain-English summary for each of the 60 flights.

---

## The "smart" part

SkyLane includes an AI model **we trained ourselves** to understand drone incident
reports. After training, it sorts a new report into the right category about **9 times
out of 10**. And it's honest: some reports describe two problems at once and are
genuinely ambiguous, so the model gets those wrong occasionally — just like a person
would. That realism is the point, not a flaw.

---

## Try it yourself

No special hardware needed — it runs on a normal laptop using a safe, made-up dataset.

```bash
# 1. one-time setup (needs Python 3.11)
python -m venv .venv
.venv\Scripts\activate            # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# 2. run the pipeline
python simulation/simulate_stream.py     # create the drone data
python spark/deconflict.py               # catch & resolve close calls
python ingestion/load_to_warehouse.py    # store it
python ml/predict.py                     # sort incidents + write briefings

# 3. (optional) train the AI, then re-run predict
python ml/train_incident_classifier.py

# 4. open the dashboard
pip install streamlit
streamlit run dashboard/app.py
```

---

## For the technically curious

Under the friendly surface, SkyLane is a full modern data pipeline:

| Step | What it means | Tech used |
|------|----------------|-----------|
| Collect | Stream live drone telemetry | **Kafka** (with an offline simulator, so no broker needed) |
| Process | Detect drones too close in 3D and resolve by priority | **Spark** (pandas fallback included) |
| Store | Keep everything queryable | **DuckDB** data warehouse |
| Model | Turn raw data into clean tables (flights, close calls, airspace use) | **dbt** |
| Understand | Sort incident reports into 6 categories | our own **fine-tuned DistilBERT** (~90% macro-F1) |
| Summarize | Auto-write a briefing per mission | grounded natural-language generation |
| Orchestrate | Run the whole thing on a schedule | **Airflow** |
| Show | Live operations dashboard | **Streamlit** |

**Project layout**

```
simulation/   drone + airspace simulator, Kafka producer/consumer
spark/        3D close-call detection & resolution
ingestion/    load into the warehouse
dbt/          data models (staging + marts)
airflow/      pipeline schedule
ml/           train the AI model + generate briefings
dashboard/    the Streamlit dashboard
```

> Swap the local DuckDB warehouse for Snowflake or BigQuery by editing one config file.
> The whole stack is designed to scale from a laptop to the cloud unchanged.

---

*Built as a portfolio project demonstrating end-to-end data engineering and applied AI.*