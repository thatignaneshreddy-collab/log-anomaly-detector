"""
train_model.py

Generates a synthetic training batch of logs (mostly normal, some
deliberately anomalous), builds feature vectors, trains an Isolation
Forest on them, and saves the trained model to disk.

This is the BATCH TRAINING stage (SRS Section 4.4.1) -- run once
(or periodically, later via Airflow), separate from real-time inference.
"""

import random
import pickle
import os
from datetime import datetime, timedelta, timezone

from sklearn.ensemble import IsolationForest

from preprocessing import fit_tfidf_vectorizer, build_feature_vector
from log_templates import generate_normal_log, generate_anomalous_log

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "models", "isolation_forest.pkl")

# "Normal" log patterns -- the everyday, expected behavior


def generate_training_batch(num_normal=950, num_anomalous=50):
    """
    Builds a list of synthetic log dicts: mostly normal, some anomalous.
    Each log also carries an 'is_intended_anomaly' flag (NOT used as a
    feature -- only kept for our own verification afterward, since
    Isolation Forest is unsupervised and never sees this flag).
    """
    logs = []
    base_time = datetime.now(timezone.utc)

    for i in range(num_normal):
        level, message = generate_normal_log()
        logs.append({
            "timestamp": (base_time + timedelta(seconds=i)).isoformat(),
            "level": level,
            "message": message,
            "is_intended_anomaly": False
        })

    for i in range(num_anomalous):
        level, message = generate_anomalous_log()
        logs.append({
            "timestamp": (base_time + timedelta(seconds=i)).isoformat(),
            "level": level,
            "message": message,
            "is_intended_anomaly": True
        })

    random.shuffle(logs)
    return logs


def main():
    print("Generating synthetic training batch...")
    training_logs = generate_training_batch(num_normal=950, num_anomalous=150)
    print(f"Generated {len(training_logs)} logs "
          f"({sum(1 for l in training_logs if l['level'] != 'ERROR')} normal-ish, "
          f"{sum(1 for l in training_logs if l['level'] == 'ERROR')} error-level)")

    print("Fitting TF-IDF vectorizer on log messages...")
    messages = [log["message"] for log in training_logs]
    vectorizer = fit_tfidf_vectorizer(messages)

    print("Building feature vectors...")
    feature_vectors = [build_feature_vector(log, vectorizer) for log in training_logs]

    print("Training Isolation Forest...")
   # contamination MUST match the actual proportion of anomalies in
    # this training batch: 150 anomalous / 1100 total = ~0.136.
    # (Earlier we mistakenly kept this fixed at 0.05 after increasing
    # num_anomalous to 150 -- that mismatch forced the model to
    # under-flag real anomalies just to hit an artificially low target
    # rate. contamination should reflect what's actually in the data
    # you're fitting on, not a separate "expected real-world rate.")
    contamination_rate = 150 / (950 + 150)

    model = IsolationForest(
        n_estimators=100,
        contamination=contamination_rate,
        random_state=42
    )
    model.fit(feature_vectors)

    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)

    print(f"Model trained and saved to {MODEL_PATH}")

    # Sanity check: did the model's flags actually overlap with the
    # logs we INTENDED as anomalous? (This comparison is for our own
    # verification only -- the model itself never saw these labels.)
    predictions = model.predict(feature_vectors)  # 1 = normal, -1 = anomaly
    num_flagged = sum(1 for p in predictions if p == -1)
    print(f"\nModel flagged {num_flagged} / {len(feature_vectors)} logs as anomalous.")

    true_positives = sum(
        1 for log, pred in zip(training_logs, predictions)
        if log["is_intended_anomaly"] and pred == -1
    )
    false_negatives = sum(
        1 for log, pred in zip(training_logs, predictions)
        if log["is_intended_anomaly"] and pred == 1
    )
    false_positives = sum(
        1 for log, pred in zip(training_logs, predictions)
        if not log["is_intended_anomaly"] and pred == -1
    )

    total_intended_anomalies = sum(1 for log in training_logs if log["is_intended_anomaly"])

    print(f"\nVerification against intended labels (unsupervised model never saw these):")
    print(f"  Intended anomalies in batch: {total_intended_anomalies}")
    print(f"  Correctly flagged (true positives): {true_positives}")
    print(f"  Missed (false negatives): {false_negatives}")
    print(f"  Normal logs wrongly flagged (false positives): {false_positives}")
    print(f"  Recall on intended anomalies: {true_positives / total_intended_anomalies:.1%}")


if __name__ == "__main__":
    main()