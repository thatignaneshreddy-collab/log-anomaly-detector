"""
registry.py

Central place to look up a format adapter by name. Adding support
for a new log source means writing one new adapter file and
registering it here -- nothing else in the system changes.
"""

from format_adapters.hdfs_adapter import HDFSAdapter
from format_adapters.generic_adapter import GenericAdapter
from format_adapters.base import LogFormatAdapter

_ADAPTERS = {
    "hdfs": HDFSAdapter(),
    "generic": GenericAdapter(),
}


def get_adapter(name: str) -> "LogFormatAdapter":
    adapter = _ADAPTERS.get(name.lower())
    if adapter is None:
        raise ValueError(
            f"No adapter registered for '{name}'. "
            f"Available: {list(_ADAPTERS.keys())}"
        )
    return adapter


def list_adapters() -> list[str]:
    return list(_ADAPTERS.keys())