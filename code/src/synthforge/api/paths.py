"""Where the server keeps saved configurations and run packs.

A folder from the environment (for example a Docker volume) is used if the server can write to it. If it cannot (a
mounted host folder owned by someone else), the server logs a warning and uses a temporary folder instead, so saving a
configuration or starting a run never fails because of folder permissions. What is kept there is lost when the
container stops.
"""

from __future__ import annotations

import logging
import os
import tempfile
import uuid
from pathlib import Path

log = logging.getLogger("synthforge")


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".write-test-{uuid.uuid4().hex[:8]}"
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


def data_dir(env_name: str, default_name: str) -> Path:
    """The folder named by the environment variable if it is usable, else a temporary one."""
    wanted = os.environ.get(env_name)
    if wanted and _writable(Path(wanted)):
        return Path(wanted)
    fallback = Path(tempfile.gettempdir()) / default_name
    if wanted:
        log.warning("%s=%s cannot be written to; using %s instead (nothing saved there survives a restart).",
                    env_name, wanted, fallback)
    return fallback
