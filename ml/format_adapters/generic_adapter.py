"""
generic_adapter.py

Fallback adapter for log sources with no dedicated parser. Treats
the entire line as the message and infers a level from common
keywords -- the same heuristic our own producer/consumer already
used for plain-text uploads. This guarantees the pipeline never
hard-fails just because a log source wasn't explicitly coded for;
it degrades gracefully instead.
"""

from datetime import datetime, timezone
from format_adapters.base import LogFormatAdapter


class GenericAdapter(LogFormatAdapter):
    name = "generic"

    def parse_line(self, raw_line: str) -> dict | None:
        line = raw_line.strip()
        if not line:
            return None

        upper = line.upper()
        if "ERROR" in upper or "FATAL" in upper or "CRITICAL" in upper:
            level = "ERROR"
        elif "WARN" in upper:
            level = "WARNING"
        else:
            level = "INFO"

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "message": line,
        }