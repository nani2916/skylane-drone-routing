"""
3D route deconfliction over drone telemetry.

Detects LOSS OF SEPARATION between two assets at the same instant:
  horizontal distance < SEP_HORIZONTAL_M  AND  |alt diff| < SEP_VERTICAL_M
then recommends a resolution: the LOWER-priority sortie changes altitude band
(climbs) or holds. Priority order: URGENT > PRIORITY > ROUTINE (LOG MEDEVAC wins).

Primary engine: PySpark (shown for the resume). If Spark/Java is unavailable,
it transparently falls back to an identical pandas implementation so the repo
always runs. Both write conflicts.parquet + resolutions.parquet to data/raw.
"""
import os
import pandas as pd
import numpy as np
from simulation.config import CFG

PRIORITY_RANK = {"URGENT": 3, "PRIORITY": 2, "ROUTINE": 1}

def _grid(df):
    df = df.copy()
    df["gx"] = (df["x_m"] // CFG.cell_size_m).astype(int)
    df["gy"] = (df["y_m"] // CFG.cell_size_m).astype(int)
    return df

def find_conflicts_pandas(tel: pd.DataFrame) -> pd.DataFrame:
    tel = _grid(tel)
    # self-join within the same instant + same grid cell to limit pair volume
    j = tel.merge(tel, on=["t_s", "gx", "gy"], suffixes=("_a", "_b"))
    j = j[j["asset_id_a"] < j["asset_id_b"]]                # unordered unique pairs
    dh = np.hypot(j["x_m_a"] - j["x_m_b"], j["y_m_a"] - j["y_m_b"])
    dv = (j["alt_m_a"] - j["alt_m_b"]).abs()
    hit = j[(dh < CFG.sep_h_m) & (dv < CFG.sep_v_m)].copy()
    hit["h_sep_m"] = dh[hit.index].round(1)
    hit["v_sep_m"] = dv[hit.index].round(1)
    cols = ["t_s", "event_ts_a", "asset_id_a", "mission_id_a", "priority_a", "alt_m_a",
            "asset_id_b", "mission_id_b", "priority_b", "alt_m_b", "h_sep_m", "v_sep_m"]
    out = hit[cols].reset_index(drop=True)
    out.insert(0, "conflict_id", ["CONF%05d" % i for i in range(len(out))])
    return out

def resolve(conflicts: pd.DataFrame) -> pd.DataFrame:
    rows = []
    band = CFG.alt_band_m
    for _, c in conflicts.iterrows():
        ra = PRIORITY_RANK.get(c["priority_a"], 1)
        rb = PRIORITY_RANK.get(c["priority_b"], 1)
        # move the lower-priority asset (tie -> asset_b)
        if ra < rb:
            mv, frm = c["asset_id_a"], c["alt_m_a"]
        else:
            mv, frm = c["asset_id_b"], c["alt_m_b"]
        to = frm + band if frm + band <= CFG.alt_max_m else frm - band
        action = "CLIMB_ONE_BAND" if to > frm else "DESCEND_ONE_BAND"
        rows.append(dict(conflict_id=c["conflict_id"], asset_to_move=mv,
                         from_alt_m=frm, to_alt_m=to, action=action))
    return pd.DataFrame(rows)

def run_pandas(tel):
    print("[engine] pandas")
    return find_conflicts_pandas(tel)

def run_spark(tel_path, out_dir):
    from pyspark.sql import SparkSession, functions as F, Window
    spark = SparkSession.builder.appName("skylane-deconflict").getOrCreate()
    df = spark.read.parquet(tel_path)
    df = df.withColumn("gx", (F.col("x_m")/CFG.cell_size_m).cast("int")) \
           .withColumn("gy", (F.col("y_m")/CFG.cell_size_m).cast("int"))
    a = df.alias("a"); b = df.alias("b")
    j = a.join(b, on=["t_s", "gx", "gy"]) \
         .where(F.col("a.asset_id") < F.col("b.asset_id"))
    dh = F.hypot(F.col("a.x_m")-F.col("b.x_m"), F.col("a.y_m")-F.col("b.y_m"))
    dv = F.abs(F.col("a.alt_m")-F.col("b.alt_m"))
    hit = j.where((dh < CFG.sep_h_m) & (dv < CFG.sep_v_m)) \
           .select(
               F.col("t_s"), F.col("a.event_ts").alias("event_ts_a"),
               F.col("a.asset_id").alias("asset_id_a"), F.col("a.mission_id").alias("mission_id_a"),
               F.col("a.priority").alias("priority_a"), F.col("a.alt_m").alias("alt_m_a"),
               F.col("b.asset_id").alias("asset_id_b"), F.col("b.mission_id").alias("mission_id_b"),
               F.col("b.priority").alias("priority_b"), F.col("b.alt_m").alias("alt_m_b"),
               F.round(dh,1).alias("h_sep_m"), F.round(dv,1).alias("v_sep_m"))
    pdf = hit.toPandas()
    spark.stop()
    print("[engine] spark")
    pdf.insert(0, "conflict_id", ["CONF%05d" % i for i in range(len(pdf))])
    return pdf

def main():
    tel_path = f"{CFG.raw_path}/telemetry.parquet"
    if not os.path.exists(tel_path):
        raise SystemExit("No telemetry. Run: python simulation/simulate_stream.py")
    try:
        conflicts = run_spark(tel_path, CFG.raw_path)
    except Exception as e:
        print(f"[warn] Spark unavailable ({type(e).__name__}); using pandas fallback.")
        conflicts = run_pandas(pd.read_parquet(tel_path))

    resolutions = resolve(conflicts)
    conflicts.to_parquet(f"{CFG.raw_path}/conflicts.parquet", index=False)
    resolutions.to_parquet(f"{CFG.raw_path}/resolutions.parquet", index=False)
    print(f"conflicts={len(conflicts)}  resolutions={len(resolutions)} -> {CFG.raw_path}")

if __name__ == "__main__":
    main()
