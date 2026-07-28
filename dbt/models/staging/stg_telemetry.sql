select event_ts, t_s, asset_id, mission_id, role, priority, phase,
       x_m, y_m, alt_m, speed_mps, battery_pct, link
from raw.telemetry
