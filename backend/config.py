from __future__ import annotations

import os
import tempfile
from pathlib import Path

VECTOR_DIM = 256
CATALOG_SIZE = 1200
SEED_VERSION = "2026.11.v1"
DEFAULT_PROFILE_ID = "default"
RRF_K = 60


def is_serverless_env() -> bool:
    """Detect Vercel or ephemeral serverless runtimes where cwd may be read-only."""
    return bool(
        os.environ.get("VERCEL")
        or os.environ.get("VERCEL_ENV")
        or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
        or os.environ.get("NOW_REGION")
    )


def resolve_db_path(explicit_path: str | None = None) -> Path:
    """Resolve writable SQLite database path cleanly across local and Vercel serverless environments."""
    override = explicit_path or os.environ.get("FLUXINDEX_DB_PATH")
    if override:
        target = Path(override)
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    if is_serverless_env():
        return Path("/tmp") / "fluxindex.db"

    local_dir = Path.cwd() / "data"
    try:
        local_dir.mkdir(parents=True, exist_ok=True)
        probe = local_dir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return local_dir / "fluxindex.db"
    except OSError:
        return Path(tempfile.gettempdir()) / "fluxindex.db"
