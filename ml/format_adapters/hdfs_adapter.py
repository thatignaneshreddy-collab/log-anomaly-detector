"""
hdfs_adapter.py

Parses raw HDFS_v1 (Loghub) log lines.

Real example line:
081109 203615 148 INFO dfs.DataNode$PacketResponder: PacketResponder 1 for block blk_38865049064139660 terminating

Format: <date> <time> <pid> <LEVEL> <component>: <message>

HDFS's ground-truth labels (from Loghub's anomaly_label.csv) apply
to a whole BLOCK (identified by a blk_... ID embedded in the
message), not to each line individually. extract_group_id() pulls
that block ID out so the loader can join each line to its block's
label.
"""

import re
from datetime import datetime, timezone
from format_adapters.base import LogFormatAdapter

_LINE_RE = re.compile(
    r"^(?P<date>\d{6})\s+(?P<time>\d{6})\s+(?P<pid>\d+)\s+"
    r"(?P<level>[A-Z]+)\s+(?P<component>\S+):\s*(?P<message>.*)$"
)
_BLOCK_RE = re.compile(r"(blk_-?\d+)")


class HDFSAdapter(LogFormatAdapter):
    name = "hdfs"

    def parse_line(self, raw_line: str) -> dict | None:
        m = _LINE_RE.match(raw_line.strip())
        if not m:
            return None

        # HDFS dates are YYMMDD, times are HHMMSS -- reconstruct a
        # real timestamp. Assumes 20xx (dataset is from 2008-2009,
        # but exact year doesn't matter for our feature set).
        date_str, time_str = m.group("date"), m.group("time")
        try:
            ts = datetime.strptime(f"20{date_str}{time_str}", "%Y%m%d%H%M%S")
            ts = ts.replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            ts = datetime.now(timezone.utc).isoformat()

        return {
            "timestamp": ts,
            "level": m.group("level").upper(),
            "message": f"{m.group('component')}: {m.group('message')}",
        }

    def extract_group_id(self, raw_line: str) -> str | None:
        m = _BLOCK_RE.search(raw_line)
        return m.group(1) if m else None