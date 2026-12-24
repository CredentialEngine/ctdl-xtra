from __future__ import annotations

from pathlib import Path

CGROUP_DIR = Path("/sys/fs/cgroup")
BYTES_PER_MIB = 1024 * 1024
UNKNOWN = "unknown"


def _mib(path: Path) -> str:
    try:
        value = path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return UNKNOWN
    if not value.isdigit():
        return UNKNOWN
    return f"{int(value) // BYTES_PER_MIB}Mi"


def memory_text(cgroup_dir: Path = CGROUP_DIR) -> str:
    used = _mib(cgroup_dir / "memory.current")
    peak = _mib(cgroup_dir / "memory.peak")
    return f"{used} (peak {peak})"
