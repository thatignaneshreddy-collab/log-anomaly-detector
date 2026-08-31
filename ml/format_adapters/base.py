"""
base.py

Defines the common interface every log-format adapter must follow.
An adapter's only job: take ONE raw line of text from a specific
log source, and return it in our standard shape:

    {"timestamp": str, "level": str, "message": str}

or None if the line isn't a parseable log event (e.g. a blank line,
a continuation line, or a line that doesn't match the expected
format at all).

This is the seam that makes the rest of the system format-agnostic:
preprocessing.py, train_model.py, the consumer, and the API never
know or care which adapter produced a given log dict.
"""

from abc import ABC, abstractmethod


class LogFormatAdapter(ABC):
    name: str = "base"

    @abstractmethod
    def parse_line(self, raw_line: str) -> dict | None:
        """Parses one raw log line. Returns a standard log dict or None."""
        raise NotImplementedError

    def extract_group_id(self, raw_line: str) -> str | None:
        """
        Optional: extracts a grouping key (e.g. HDFS block ID) from
        a raw line, used when a dataset's ground-truth labels apply
        to a GROUP of lines rather than each line individually.
        Adapters that don't have this concept can leave this as None.
        """
        return None