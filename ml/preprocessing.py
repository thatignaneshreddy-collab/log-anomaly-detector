"""
preprocessing.py

Converts raw log entries (dicts with timestamp, level, message) into
numeric feature vectors that the Isolation Forest model can use.

This module is shared by:
- train_model.py (to build features for training)
- the Kafka consumer (to build features for live inference)

Using the SAME code in both places is critical -- if training and
inference compute features differently, the model's predictions
become meaningless.
"""

import pickle
import os
import re
from sklearn.feature_extraction.text import TfidfVectorizer

LEVEL_MAP = {
    "INFO": 0,
    "WARNING": 1,
    "ERROR": 2
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VECTORIZER_PATH = os.path.join(BASE_DIR, "models", "tfidf_vectorizer.pkl")


def extract_basic_features(log_entry: dict) -> dict:
    level = log_entry.get("level", "INFO")
    message = log_entry.get("message", "")
    return {
        "level_num": LEVEL_MAP.get(level, 0),
        "msg_length": len(message),
    }


def normalize_message(message: str) -> str:
    """
    Optional helper -- not currently used. Kept for possible future
    experimentation with numeric-token normalization. An earlier
    attempt to use this collapsed too much useful variation and
    actually hurt model performance, so we left it unused.
    """
    return re.sub(r'\d+', '<NUM>', message)


def fit_tfidf_vectorizer(messages: list[str]) -> TfidfVectorizer:
    """
    Fits a TF-IDF vectorizer on the training corpus and saves it
    to disk so live inference can reuse the exact same vocabulary
    and weights. max_features=100 leaves enough room for both
    common normal-log tokens and the distinctive anomaly-related
    tokens (timeout, exhausted, unauthorized, etc.) to coexist
    in the vocabulary.
    """
    vectorizer = TfidfVectorizer(max_features=100)
    vectorizer.fit(messages)

    with open(VECTORIZER_PATH, "wb") as f:
        pickle.dump(vectorizer, f)

    return vectorizer


def load_tfidf_vectorizer() -> TfidfVectorizer:
    with open(VECTORIZER_PATH, "rb") as f:
        return pickle.load(f)


def build_feature_vector(log_entry: dict, vectorizer: TfidfVectorizer) -> list[float]:
    """
    Builds the final numeric feature vector for ONE log entry:
    [level_num, msg_length, tfidf_1, ..., tfidf_N]
    """
    basic = extract_basic_features(log_entry)
    message = log_entry.get("message", "")

    tfidf_vector = vectorizer.transform([message]).toarray()[0]

    feature_vector = [basic["level_num"], basic["msg_length"]] + tfidf_vector.tolist()
    return feature_vector