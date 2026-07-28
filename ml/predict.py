"""
Inference + briefing generation.

1) Classify every incident log with YOUR trained model  -> raw.incident_predictions
2) Generate a SITREP-style mission briefing per sortie, grounding a natural-language
   template on (a) flight stats from analytics.fct_sorties and (b) the model's
   predicted incident categories                          -> raw.mission_briefings

Falls back gracefully if the model is not trained yet (rule-based labels), so the
pipeline always completes; train the model to get real predictions.
"""
import os
import duckdb, pandas as pd
from simulation.config import CFG

MODEL_DIR = os.getenv("MODEL_DIR", "./ml/model/incident-classifier")

def classify(df):
    if not os.path.exists(os.path.join(MODEL_DIR, "config.json")):
        print(f"[info] no trained model at {MODEL_DIR}; using keyword fallback labels.")
        kw = {"gps":"Navigation","nav":"Navigation","link":"Comms","satcom":"Comms",
              "battery":"Power","fuel":"Power","separation":"Deconfliction",
              "near-miss":"Deconfliction","gimbal":"Sensor","sar":"Sensor",
              "wind":"Weather","icing":"Weather","visibility":"Weather"}
        def guess(t):
            t=t.lower()
            for k,v in kw.items():
                if k in t: return v
            return "Navigation"
        return [guess(t) for t in df["text"]], [0.0]*len(df)
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    tok = AutoTokenizer.from_pretrained(MODEL_DIR)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR).eval()
    preds, confs = [], []
    for i in range(0, len(df), 64):
        enc = tok(df["text"].iloc[i:i+64].tolist(), truncation=True,
                  padding=True, max_length=48, return_tensors="pt")
        with torch.no_grad():
            p = torch.softmax(model(**enc).logits, -1)
            c, idx = p.max(-1)
        preds += [model.config.id2label[int(j)] for j in idx]
        confs += [float(x) for x in c]
    return preds, confs

def briefing(row, incident_summary):
    role = row["role"]; mid = row["mission_id"]; asset = row["asset_id"]
    dur = row.get("duration_min", 0); batt = row.get("min_battery_pct", 0)
    inc = incident_summary.get(mid, {})
    inc_txt = ", ".join(f"{k} x{v}" for k,v in sorted(inc.items(), key=lambda z:-z[1])) or "none reported"
    if role == "ISR":
        line = (f"ISR SORTIE {mid} ({asset}, {row.get('sensor','EO/IR')}): on-station "
                f"~{row.get('coverage_min',0)} min over {row.get('aoi','AOI')}; "
                f"{dur} min airborne, min battery {batt}%.")
    else:
        done = "DELIVERED" if row.get("delivery_completed") else "INCOMPLETE"
        line = (f"RESUPPLY SORTIE {mid} ({asset}, {row.get('cargo','CARGO')}, "
                f"{row['priority']}): {done}; {dur} min transit, min battery {batt}%.")
    flag = ""
    if inc.get("Deconfliction"): flag += " ⚠ loss-of-separation event(s)."
    if batt is not None and batt < 15: flag += " ⚠ low battery reserve."
    if inc.get("Comms"): flag += " ⚠ datalink degradation."
    return line + f" Incidents: {inc_txt}.{flag}"

def main():
    con = duckdb.connect(CFG.warehouse)
    inc = con.execute("SELECT incident_id, mission_id, text FROM raw.incidents").df()
    preds, confs = classify(inc)
    inc_pred = pd.DataFrame({"incident_id": inc["incident_id"],
                             "mission_id": inc["mission_id"],
                             "predicted_category": preds, "confidence": confs})
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    con.execute("CREATE OR REPLACE TABLE raw.incident_predictions AS SELECT * FROM inc_pred")

    # per-mission incident category counts (from model predictions)
    summ = (inc_pred.groupby(["mission_id","predicted_category"]).size()
            .reset_index(name="n"))
    inc_summary = {}
    for _, r in summ.iterrows():
        inc_summary.setdefault(r["mission_id"], {})[r["predicted_category"]] = int(r["n"])

    # sortie stats: prefer dbt mart, else compute a quick version from raw
    try:
        sorties = con.execute("SELECT * FROM analytics.fct_sorties").df()
    except Exception:
        sorties = con.execute("""
            WITH t AS (
              SELECT mission_id,
                     any_value(asset_id) AS asset_id,
                     any_value("role") AS "role",
                     any_value(priority) AS priority,
                     round((max(t_s)-min(t_s))/60.0,1) AS duration_min,
                     round(min(battery_pct),1) AS min_battery_pct,
                     round(sum(CASE WHEN phase='ORBIT' THEN 1 ELSE 0 END)*5/60.0,1) AS coverage_min,
                     max(CASE WHEN phase='DELIVER' THEN 1 ELSE 0 END) AS delivered
              FROM raw.telemetry GROUP BY mission_id)
            SELECT t.*, t.delivered=1 AS delivery_completed,
                   m.aoi, m.sensor, m.cargo
            FROM t LEFT JOIN raw.missions m USING (mission_id)""").df()

    briefs = [{"mission_id": r["mission_id"], "role": r["role"],
               "briefing": briefing(r, inc_summary)} for _, r in sorties.iterrows()]
    briefs_df = pd.DataFrame(briefs)
    con.execute("CREATE OR REPLACE TABLE raw.mission_briefings AS SELECT * FROM briefs_df")
    con.close()
    print(f"wrote {len(inc_pred)} incident predictions and {len(briefs_df)} mission briefings")
    print("\nSample briefings:")
    for b in briefs[:4]:
        print(" -", b["briefing"])

if __name__ == "__main__":
    main()
