"""Central config, read from environment (.env)."""
import os
from dataclasses import dataclass

def _f(k, d): return float(os.getenv(k, d))
def _i(k, d): return int(os.getenv(k, d))

@dataclass
class Config:
    airspace_size_m: float = _f("AIRSPACE_SIZE_M", 10000)
    cell_size_m: float     = _f("CELL_SIZE_M", 500)
    alt_min_m: float       = _f("ALT_MIN_M", 20)
    alt_max_m: float       = _f("ALT_MAX_M", 120)
    alt_band_m: float      = _f("ALT_BAND_M", 20)
    n_assets: int          = _i("N_DRONES", 60)
    sim_minutes: int       = _i("SIM_MINUTES", 30)
    step_seconds: int      = _i("STEP_SECONDS", 5)
    sep_h_m: float         = _f("SEP_HORIZONTAL_M", 60)
    sep_v_m: float         = _f("SEP_VERTICAL_M", 15)
    n_incidents: int       = _i("N_INCIDENTS", 1500)
    raw_path: str          = os.getenv("RAW_DATA_PATH", "./data/raw")
    warehouse: str         = os.getenv("WAREHOUSE_PATH", "./warehouse/skylane.duckdb")
    kafka_bootstrap: str   = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
    kafka_topic: str       = os.getenv("KAFKA_TOPIC", "drone-telemetry")

CFG = Config()
