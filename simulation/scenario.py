"""
Build a defense ISR + logistics-resupply scenario and generate telemetry.

Roles (NON-WEAPONS):
  ISR  - fly to a named Area of Interest (AOI) and orbit to provide sensor coverage
  LOG  - logistics resupply: transit from a Forward Operating Base (FOB) to a
         delivery point carrying cargo (e.g., MEDEVAC/medical supply = high priority)

Everything here is simulated. No targeting, weapons, or lethal-system logic.
"""
import math, random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, timezone
from simulation.config import CFG

random.seed(7); np.random.seed(7)
BASE_TIME = datetime(2026, 1, 1, 6, 0, 0, tzinfo=timezone.utc)

PLATFORMS = ["RQ-Scout", "Grey-Heron", "Puma-LE", "Raven-B", "Mule-Cargo"]
SENSORS   = ["EO/IR", "SAR", "SIGINT-relay", "Multispectral"]

def _band_center(alt):
    b = int((alt - CFG.alt_min_m) // CFG.alt_band_m)
    return CFG.alt_min_m + b * CFG.alt_band_m + CFG.alt_band_m / 2

def build_scenario():
    """Return (assets_df, missions list). Missions carry a flight plan for telemetry."""
    assets, missions = [], []
    # A few altitude "lanes" so that some sorties naturally contend for airspace.
    lanes = [ _band_center(a) for a in np.linspace(CFG.alt_min_m+10, CFG.alt_max_m-10, 3) ]
    fob = np.array([CFG.airspace_size_m*0.1, CFG.airspace_size_m*0.1])  # forward base corner

    for i in range(CFG.n_assets):
        role = "ISR" if i % 2 == 0 else "LOG"
        platform = random.choice(PLATFORMS)
        speed = random.uniform(12, 22)                      # m/s
        alt = random.choice(lanes)
        start_s = random.randint(0, CFG.sim_minutes*60 // 2)
        asset_id = f"UAS-{i:03d}"

        if role == "ISR":
            aoi = f"AOI-{random.randint(1,6)}"
            center = np.random.uniform(0.25, 0.85, 2) * CFG.airspace_size_m
            priority = random.choice(["ROUTINE", "PRIORITY"])
            payload = random.choice(SENSORS)
            missions.append(dict(
                mission_id=f"M{i:03d}", asset_id=asset_id, role=role, priority=priority,
                aoi=aoi, sensor=payload, alt=alt, speed=speed, start_s=start_s,
                p0=fob.copy(), center=center, orbit_r=random.uniform(250, 400),
            ))
        else:  # LOG
            dest = np.random.uniform(0.2, 0.9, 2) * CFG.airspace_size_m
            cargo = random.choice(["MEDEVAC", "AMMO-RESUPPLY", "RATIONS", "PARTS"])
            # medical/casualty resupply is top priority
            priority = "URGENT" if cargo == "MEDEVAC" else random.choice(["ROUTINE", "PRIORITY"])
            missions.append(dict(
                mission_id=f"M{i:03d}", asset_id=asset_id, role=role, priority=priority,
                cargo=cargo, alt=alt, speed=speed, start_s=start_s,
                p0=fob.copy(), dest=dest,
            ))

        assets.append(dict(
            asset_id=asset_id, platform=platform, role=role,
            endurance_min=random.randint(45, 240), base="FOB-Alpha",
        ))

    return pd.DataFrame(assets), missions

def _positions_for_mission(m):
    """Yield (t_s, x, y, alt, phase) samples for one mission over the sim window."""
    step = CFG.step_seconds
    total = CFG.sim_minutes * 60
    p0 = np.array(m["p0"], dtype=float)

    if m["role"] == "LOG":
        p1 = np.array(m["dest"], dtype=float)
        dist = float(np.linalg.norm(p1 - p0))
        dur = max(dist / m["speed"], step)
        for t in range(m["start_s"], min(m["start_s"] + int(dur) + 20, total)+1, step):
            frac = min((t - m["start_s"]) / dur, 1.0)
            pos = p0 + frac * (p1 - p0)
            phase = "TRANSIT" if frac < 1.0 else "DELIVER"
            yield t, pos[0], pos[1], m["alt"], phase
    else:  # ISR: transit to AOI center, then orbit
        c = np.array(m["center"], dtype=float)
        dist = float(np.linalg.norm(c - p0))
        t_transit = max(dist / m["speed"], step)
        for t in range(m["start_s"], total+1, step):
            dt = t - m["start_s"]
            if dt <= t_transit:
                frac = dt / t_transit
                pos = p0 + frac * (c - p0)
                phase = "TRANSIT"
            else:
                ang = (dt - t_transit) / 60.0 * 2*math.pi / 3   # ~3 min per orbit
                pos = c + m["orbit_r"] * np.array([math.cos(ang), math.sin(ang)])
                phase = "ORBIT"
            yield t, pos[0], pos[1], m["alt"], phase

def generate_telemetry(missions):
    """Yield telemetry event dicts (time-ordered enough for streaming/replay)."""
    events = []
    for m in missions:
        battery = 100.0
        for (t, x, y, alt, phase) in _positions_for_mission(m):
            battery = max(battery - random.uniform(0.03, 0.15), 0)
            link = random.choices(["OK", "DEGRADED", "LOST"], weights=[92, 6, 2])[0]
            ts = (BASE_TIME + timedelta(seconds=t)).isoformat()
            events.append(dict(
                event_ts=ts, t_s=t, asset_id=m["asset_id"], mission_id=m["mission_id"],
                role=m["role"], priority=m["priority"], phase=phase,
                x_m=round(x,1), y_m=round(y,1), alt_m=round(alt,1),
                speed_mps=round(m["speed"],1), battery_pct=round(battery,1), link=link,
            ))
    events.sort(key=lambda e: (e["t_s"], e["asset_id"]))
    return events

# ---- labeled incident logs, used to train YOUR OWN LLM ----
# Realistic + intentionally hard: many phrasings, vocabulary shared ACROSS classes,
# plus distractor clauses and occasional ambiguous multi-symptom logs. This prevents
# a trivial 100% and yields a believable confusion matrix.
PRIMARY = {
    "Navigation": [
        "GPS accuracy degraded over the ridge and the position solution began to drift",
        "lost satellite lock entering the valley, fell back to inertial navigation",
        "navigation state diverging, suspect multipath near the structures",
        "position estimate wandered off the planned track by a wide margin",
        "GNSS reception intermittent, heading hold became unreliable",
        "the nav solution jumped after the turn, waypoint capture was off",
        "dead-reckoning drift accumulated with no GPS fix available",
    ],
    "Comms": [
        "primary datalink dropped and we failed over to the SATCOM relay",
        "command link went intermittent with several seconds of no downlink",
        "telemetry signal degraded near the tree line, bandwidth collapsed",
        "control link latency spiked and the video feed stuttered",
        "lost the radio for a stretch, re-acquired after climbing",
        "downlink signal weak on the far leg, packets dropping",
        "beyond-line-of-sight link marginal, handover to relay was rough",
    ],
    "Power": [
        "battery dropped below the reserve threshold so we started the recovery",
        "fuel state low for the tasked duration, requested a relief asset",
        "rapid battery drain in the headwind, endurance shorter than planned",
        "pack voltage sagged under load, remaining time estimate fell fast",
        "state of charge hit the bingo level earlier than briefed",
        "power reserve marginal after the extended orbit, cut the sortie short",
        "cell temperature climbed and available capacity dropped",
    ],
    "Deconfliction": [
        "loss of separation with a friendly asset in the same corridor, climbed a band",
        "near-miss on ingress, control directed a hold at the entry gate",
        "two sorties converged on the same waypoint, altitude deconfliction applied",
        "traffic alert as another platform crossed our track, we broke off",
        "spacing eroded in the transit lane, took vertical separation",
        "conflicting routing put us nose-to-nose, resolved with a hold",
        "airspace contention at the gate forced a re-sequence",
    ],
    "Sensor": [
        "EO/IR gimbal faulted and imagery went intermittent over the area",
        "SAR payload failed its self-test so coverage was incomplete",
        "multispectral sensor overheated and we reduced the duty cycle",
        "camera stabilization dropped out, the picture smeared",
        "payload processor rebooted mid-orbit, lost a segment of collection",
        "optics fogged and target discrimination degraded",
        "sensor turret stuck off-boresight, coverage of the AOI suffered",
    ],
    "Weather": [
        "crosswinds above limits on the delivery leg, held for a window",
        "icing risk at altitude so we descended below the layer",
        "visibility dropped in blowing dust and coverage was impaired",
        "gusts knocked us off the approach twice before it settled",
        "turbulence on the ridge line made the orbit ragged",
        "a squall moved through the AOI and we repositioned",
        "low cloud forced a lower transit altitude than planned",
    ],
}

# Distractor clauses mention OTHER domains' vocabulary but are secondary context.
# They deliberately create surface overlap so the task is non-trivial.
DISTRACTORS = [
    "datalink otherwise nominal", "battery within limits", "GPS fix was fine",
    "no other traffic reported", "sensor feed unaffected", "winds were light",
    "power state green", "link quality good", "position solution steady",
    "coverage otherwise on plan", "crew acknowledged", "logged for the AAR",
]

def build_incidents(missions, n):
    """Incident logs with realistic, IRREDUCIBLE difficulty.

    ~22% of logs describe two genuine symptoms from different classes with no cue
    as to which is the root cause, and are labeled either one at random (models
    disagree here, just like human annotators). This caps accuracy in a believable
    ~85-90% range regardless of model power. The rest are single-cause logs,
    sometimes with a harmless distractor clause.
    """
    rows = []
    cats = list(PRIMARY)
    for i in range(n):
        m = random.choice(missions)
        if random.random() < 0.22:
            cat, other = random.sample(cats, 2)                 # two distinct classes
            clauses = [random.choice(PRIMARY[cat]), random.choice(PRIMARY[other])]
            random.shuffle(clauses)
            label = random.choice([cat, other])                 # genuinely ambiguous
        else:
            cat = random.choice(cats)
            clauses = [random.choice(PRIMARY[cat])]
            if random.random() < 0.35:
                clauses.append(random.choice(DISTRACTORS))      # harmless context
            random.shuffle(clauses)
            label = cat
        text = "; ".join(clauses)
        text = text[0].upper() + text[1:] + "."
        rows.append(dict(
            incident_id=f"INC{i:05d}", asset_id=m["asset_id"], mission_id=m["mission_id"],
            role=m["role"], text=text, category=label,
        ))
    return pd.DataFrame(rows)