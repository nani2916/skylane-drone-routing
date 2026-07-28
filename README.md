# SkyLane — Defense ISR & Resupply Route Deconfliction

An end-to-end **data engineering + AI** platform for a fleet of uncrewed aircraft (UAS)
flying two mission types over a shared 3D airspace:

- **ISR** — fly to a named Area of Interest (AOI) and orbit to provide sensor coverage.
- **Resupply (LOG)** — logistics delivery from a forward base (e.g. MEDEVAC / medical
  resupply is top priority) to a delivery point.

The platform streams live telemetry, runs **3D route deconfliction** (detects loss of
separation between assets and recommends altitude changes by mission priority), models
everything in a tested **warehouse**, and uses **your own fine-tuned LLM** to classify
incident logs and auto-generate **SITREP-style mission briefings**.

> Scope note: this is a simulated, **non-weapons** system — surveillance, logistics, and
> airspace deconfliction only. No targeting or lethal-system logic.

## Why this stands out on a resume
Real-time streaming + big-data processing + analytics engineering + a self-trained
transformer, in a defense-tech domain that's highly current. It exercises **Kafka,
Spark, Airflow, dbt, a columnar warehouse, and your own LLM** — end to end.

## Architecture

```
              ┌──────────────────────── Airflow DAG (every 30 min) ────────────────────────┐
              │                                                                             │
 Kafka  ──▶ telemetry topic ──▶ Spark deconfliction ──▶ DuckDB warehouse ──▶ dbt ──▶ your LLM
 (producer)   (drone-telemetry)   (3D loss-of-sep +        (raw schema)     (staging   (classify
      ▲            │               priority resolution)         │           + marts)    incidents +
      │       consumer ─▶ data/raw/telemetry.parquet            │              │        briefings)
 simulate_stream.py (no-broker fallback: same data, no Kafka needed)          ▼              ▼
                                                            analytics.fct_sorties   raw.incident_predictions
                                                            analytics.fct_conflicts raw.mission_briefings
                                                            analytics.airspace_utilization
```

**Component → tool**
- **Ingestion / streaming** — `Kafka` producer/consumer stream simulated UAS telemetry.
  `simulation/simulate_stream.py` reproduces the same data with **no broker** so the repo
  runs anywhere.
- **Processing** — `Spark` (`spark/deconflict.py`) bins telemetry into 3D corridor cells,
  detects loss of separation (horizontal < 60 m **and** vertical < 15 m), and recommends a
  resolution: the lower-priority sortie climbs a band (URGENT > PRIORITY > ROUTINE, so a
  MEDEVAC resupply keeps its route). Falls back to an identical pandas implementation if
  Spark/Java isn't installed.
- **Warehouse** — `DuckDB` (swap for Snowflake/BigQuery by editing one dbt profile).
- **Transform** — `dbt` staging + marts (`fct_sorties`, `dim_assets`, `fct_conflicts`,
  `airspace_utilization`) with tests.
- **Your own LLM** — `ml/train_incident_classifier.py` fine-tunes **DistilBERT** to classify
  incident logs into {Navigation, Comms, Power, Deconfliction, Sensor, Weather}. You own the
  weights. `ml/predict.py` scores incidents and generates a mission briefing per sortie,
  grounded on flight stats + the model's predictions.
- **Orchestration** — `Airflow` DAG runs the whole thing on a schedule.

## Quickstart (runs offline, no Kafka/Spark required)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export PYTHONPATH=$(pwd)

make sim         # simulate telemetry + incidents -> data/raw
make deconflict  # 3D route deconfliction (Spark, or pandas fallback)
make load        # load into DuckDB warehouse
make dbt         # build + test staging/marts
make train       # fine-tune YOUR incident-classifier LLM (~minutes, CPU)
make predict     # classify incidents + generate mission briefings
```

Or `make pipeline` for sim → deconflict → load → dbt → predict (train once first).

### Run the real Kafka path
```bash
docker compose -f docker-compose.kafka.yml up -d
python simulation/producer.py      # stream telemetry to the topic
python simulation/consumer.py      # land it to data/raw
```

### Run on Airflow
```bash
export AIRFLOW_HOME=$(pwd)/airflow PROJECT_ROOT=$(pwd)
airflow db init
airflow dags test skylane_pipeline $(date +%Y-%m-%d)
```

## What the LLM produces
Example auto-generated briefing (grounded on warehouse facts + model predictions):

> ISR SORTIE M034 (UAS-034, SAR): on-station ~20.7 min over AOI-6; 28.5 min airborne,
> min battery 69.6%. Incidents: Navigation x5, Power x5, Comms x4, Deconfliction x2 …
> ⚠ loss-of-separation event(s). ⚠ datalink degradation.

## Repo layout
```
simulation/   config, scenario, simulate_stream, Kafka producer/consumer
spark/        deconflict.py (3D loss-of-separation + priority resolution)
ingestion/    load_to_warehouse.py
dbt/          models/{staging,marts}, profiles
airflow/      dags/skylane_dag.py
ml/           train_incident_classifier.py (your fine-tune), predict.py (infer + briefings)
warehouse/    skylane.duckdb (created on first load)
```

## Build roadmap — take it further yourself

**Phase 0 — Run it.** Get `make pipeline` + `make train` green. Read every file.

**Phase 1 — Real streaming.** Stand up Kafka via Docker; run producer/consumer live. Add a
Spark **Structured Streaming** job that deconflicts in micro-batches instead of one shot.

**Phase 2 — Smarter routing.** Replace altitude-only resolution with time-slot / re-routing
and a cost function (fuel, priority, coverage loss). Add neighbor-cell checks so conflicts
at cell edges are caught. Add a geofenced restricted-operating-zone (ROZ) avoidance step.

**Phase 3 — Stronger AI.** Report a confusion matrix; try `distilbert` vs `roberta`. Upgrade
briefings from templated NLG to a fine-tuned **seq2seq (T5)** generator, or a small
retrieval-augmented summarizer over the sortie + incident records.

**Phase 4 — Show it off.** Build a Streamlit/Evidence dashboard over the marts: an airspace
heatmap, conflict timeline, and a live briefings feed. Containerize. Point dbt at a cloud
warehouse. Push to GitHub with screenshots.

## Resume bullets you can claim once built
- Built a streaming UAS route-deconfliction platform: **Kafka** ingestion, **Spark** 3D
  loss-of-separation detection with priority-based resolution, **dbt** models on a columnar
  **warehouse**, orchestrated by **Airflow**.
- **Fine-tuned a DistilBERT transformer** (accuracy/macro-F1 reported) to classify UAS
  incident logs into 6 categories and auto-generate SITREP-style mission briefings.
- Modeled airspace utilization, sortie performance, and conflict resolutions as tested
  dimensional marts powering an operations dashboard.
