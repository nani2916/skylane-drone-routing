"""
Kafka consumer: read telemetry from KAFKA_TOPIC and land to data/raw/telemetry.parquet.
Stops after `idle_timeout_s` seconds without new messages.
"""
import os, json
import pandas as pd
from simulation.config import CFG

def main(idle_timeout_s: int = 10):
    from kafka import KafkaConsumer
    consumer = KafkaConsumer(
        CFG.kafka_topic,
        bootstrap_servers=CFG.kafka_bootstrap,
        auto_offset_reset="earliest",
        value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        consumer_timeout_ms=idle_timeout_s * 1000,
    )
    os.makedirs(CFG.raw_path, exist_ok=True)
    rows = [msg.value for msg in consumer]
    if not rows:
        print("no messages consumed."); return
    pd.DataFrame(rows).to_parquet(f"{CFG.raw_path}/telemetry.parquet", index=False)
    print(f"consumed {len(rows)} events -> {CFG.raw_path}/telemetry.parquet")

if __name__ == "__main__":
    main()
