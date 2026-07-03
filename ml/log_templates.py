"""
log_templates.py

Single source of truth for log message patterns, used by BOTH:
- ml/train_model.py (to build the training batch)
- producer/log_producer.py (to simulate the live log stream)

WHY THIS FILE EXISTS:
Earlier, the producer and the training script each had their own
separate, slightly different lists of example log messages. This
caused "train/serve skew" -- a real ML problem where the model is
trained on one data distribution but deployed against a different
one, so it fails to recognize patterns it was never actually shown.

By having both sides import from this one file, we guarantee the
live stream and the training data come from the same underlying
vocabulary and structure (with some randomized variation added so
it's not just repeating identical fixed strings).
"""

import random

NORMAL_LOGS = [
    ("INFO", "User login successful"),
    ("INFO", "Request processed successfully"),
    ("INFO", "User logout"),
    ("INFO", "File uploaded successfully"),
    ("INFO", "Cache refreshed"),
    ("WARNING", "CPU usage high"),
    ("WARNING", "Memory usage above threshold"),
    ("WARNING", "Slow response time detected"),
]

# Anomalous messages now have a {detail} placeholder filled in randomly,
# so the model sees realistic variety instead of identical fixed strings,
# while the LIVE producer can generate the exact same style of message.
ANOMALOUS_LOGS = [
    ("ERROR", "Database connection timeout after {ms}ms retry exhausted"),
    ("ERROR", "Disk failure detected on volume {volume} unrecoverable"),
    ("ERROR", "Null pointer exception in module {module} stack trace overflow"),
    ("ERROR", "Unauthorized access attempt detected from {ip} repeated"),
    ("ERROR", "Out of memory kill triggered for process pid {pid} critical"),
]

_TIMEOUT_MS = [15000, 30000, 45000, 60000]
_VOLUMES = ["/dev/sda1", "/dev/sdb2", "/dev/nvme0n1"]
_MODULES = ["PaymentProcessor", "AuthService", "OrderQueue", "CacheManager"]
_IPS = ["192.168.1.45", "10.0.0.231", "203.0.113.9"]
_PIDS = [4421, 9931, 1187, 7765]


def generate_normal_log():
    """Returns a (level, message) tuple for a normal log line."""
    return random.choice(NORMAL_LOGS)


def generate_anomalous_log():
    """
    Returns a (level, message) tuple for an anomalous log line,
    with a randomly filled-in detail so messages aren't all identical
    -- but still recognizably from the same pattern family the model
    was trained on.
    """
    level, template = random.choice(ANOMALOUS_LOGS)

    message = template.format(
        ms=random.choice(_TIMEOUT_MS),
        volume=random.choice(_VOLUMES),
        module=random.choice(_MODULES),
        ip=random.choice(_IPS),
        pid=random.choice(_PIDS),
    )
    return level, message