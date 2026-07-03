"""
log_consumer.py

Consumes raw logs from the 'raw-logs' Kafka topic and runs LIVE
real-time inference using the trained Isolation Forest model
(SRS Section 4.4.2 -- Real-Time Inference).

Training happens separately, once, in ml/train_model.py (batch stage).
This script only LOADS the already-trained model -- it never retrains.
"""

import json
import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(PROJECT_ROOT, "ml"))

import pickle
from kafka import KafkaConsumer
from preprocessing import load_tfidf_vectorizer, build_feature_vector
from alerting import send_alert_if_needed
from storage import init_db, save_result

TOPIC_NAME = 'raw-logs'
MODEL_PATH = os.path.join(PROJECT_ROOT, "ml", "models", "isolation_forest.pkl")


def load_model():
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)


def process_log(log_entry, model, vectorizer):
    """
    Runs one log entry through the full real-time pipeline:
    feature extraction -> prediction -> side effects (alerting, etc).

    Returns a result dict so other components (dashboard, API) can
    reuse this same function later without duplicating logic.
    """
    feature_vector = build_feature_vector(log_entry, vectorizer)

    prediction = model.predict([feature_vector])[0]
    score = model.decision_function([feature_vector])[0]

    result = {
        "timestamp": log_entry.get("timestamp"),
        "level": log_entry.get("level"),
        "message": log_entry.get("message"),
        "is_anomaly": bool(prediction == -1),
        "score": float(score)
    }

    save_result(result)
    send_alert_if_needed(result)

    return result


def print_result(result):
    tag = "🚨" if result["is_anomaly"] else "  "
    label = "ANOMALY" if result["is_anomaly"] else "Normal"
    print(f"{tag} [{label:7s}] score={result['score']:+.3f} | "
          f"{result['level']:7s} | {result['message']}")


def main():
    print("Loading trained Isolation Forest model and TF-IDF vectorizer...")
    model = load_model()
    vectorizer = load_tfidf_vectorizer()
    init_db()
    print("Model loaded. Ready for live inference.\n")
    KAFKA_BOOTSTRAP = os.environ.get('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
    consumer = KafkaConsumer(
        TOPIC_NAME,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        auto_offset_reset='earliest',
        enable_auto_commit=True,
        group_id='log-processing-group',
        value_deserializer=lambda v: json.loads(v.decode('utf-8'))
    )

    print(f"Listening for logs on topic '{TOPIC_NAME}'...")
    print("Press Ctrl+C to stop.\n")

    try:
        for message in consumer:
            log_entry = message.value
            result = process_log(log_entry, model, vectorizer)
            print_result(result)

    except KeyboardInterrupt:
        print("\nStopping consumer.")
    finally:
        consumer.close()


if __name__ == "__main__":
    main()