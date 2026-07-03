import json
import sys
import os
import time
import random
from datetime import datetime, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

from kafka import KafkaProducer
from log_templates import generate_normal_log, generate_anomalous_log

KAFKA_BOOTSTRAP = os.environ.get('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')

producer = KafkaProducer(
    bootstrap_servers=KAFKA_BOOTSTRAP,
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

TOPIC_NAME = 'raw-logs'

# Most logs are normal; occasionally (10% of the time) simulate
# an anomalous event -- mirrors the 95/5 split used in training,
# slightly higher here so anomalies show up faster during demos.
ANOMALY_PROBABILITY = 0.10


def generate_log():
    if random.random() < ANOMALY_PROBABILITY:
        level, message = generate_anomalous_log()
    else:
        level, message = generate_normal_log()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "message": message
    }


if __name__ == "__main__":
    print(f"Starting producer. Sending logs to topic '{TOPIC_NAME}'...")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            log_entry = generate_log()
            producer.send(TOPIC_NAME, value=log_entry)
            print(f"Sent: {log_entry}")
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping producer.")
        producer.close()