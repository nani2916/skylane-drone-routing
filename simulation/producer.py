"""
Kafka producer: stream simulated telemetry events to KAFKA_TOPIC.
Requires a running broker (see docker-compose.kafka.yml).
Run the consumer in another terminal to land events.
"""
import json, time
from simulation.config import CFG
from simulation.scenario import build_scenario, generate_telemetry

def main():
    from kafka import KafkaProducer
    producer = KafkaProducer(
        bootstrap_servers=CFG.kafka_bootstrap,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8"),
    )
    _, missions = build_scenario()
    events = generate_telemetry(missions)
    print(f"streaming {len(events)} events -> {CFG.kafka_topic} @ {CFG.kafka_bootstrap}")
    for e in events:
        producer.send(CFG.kafka_topic, key=e["asset_id"], value=e)
        # comment out sleep for a fast backfill; keep for real-time feel
        # time.sleep(0.001)
    producer.flush()
    print("done.")

if __name__ == "__main__":
    main()
