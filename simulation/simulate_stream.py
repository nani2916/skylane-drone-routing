"""
Generate the full scenario WITHOUT needing a Kafka broker.
Writes assets, missions, telemetry, and incident logs to data/raw as parquet.
Use this to run/demo the whole pipeline offline.
"""
import os, json
import pandas as pd
from simulation.config import CFG
from simulation.scenario import build_scenario, generate_telemetry, build_incidents

def main():
    os.makedirs(CFG.raw_path, exist_ok=True)
    assets, missions = build_scenario()
    telemetry = pd.DataFrame(generate_telemetry(missions))
    incidents = build_incidents(missions, CFG.n_incidents)

    # flatten mission plans (drop numpy arrays) for storage
    miss_store = []
    for m in missions:
        miss_store.append({k: (list(v) if hasattr(v, "tolist") else v)
                           for k, v in m.items() if k not in ("p0","center","dest")})
    missions_df = pd.DataFrame(miss_store)

    assets.to_parquet(f"{CFG.raw_path}/assets.parquet", index=False)
    missions_df.to_parquet(f"{CFG.raw_path}/missions.parquet", index=False)
    telemetry.to_parquet(f"{CFG.raw_path}/telemetry.parquet", index=False)
    incidents.to_parquet(f"{CFG.raw_path}/incidents.parquet", index=False)
    print(f"assets={len(assets)} missions={len(missions_df)} "
          f"telemetry_events={len(telemetry)} incidents={len(incidents)} -> {CFG.raw_path}")

if __name__ == "__main__":
    main()
