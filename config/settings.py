"""Validated environment-driven local settings."""
from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path
@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str = "VAIDH"
    environment: str = "local"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    database_path: Path = Path("data/vaidh.sqlite3")
    artifacts_dir: Path = Path("artifacts")
    logs_dir: Path = Path("logs")
    max_upload_bytes: int = 30 * 1024 * 1024
    @classmethod
    def from_env(cls) -> "Settings":
        base=Path(__file__).resolve().parents[1]; level=os.getenv("VAIDH_LOG_LEVEL","INFO").upper()
        if level not in {"DEBUG","INFO","WARNING","ERROR","CRITICAL"}: raise ValueError("VAIDH_LOG_LEVEL must be a standard logging level")
        runtime = base.parent / "vaidh-local-runtime"
        return cls(environment=os.getenv("VAIDH_ENV","local").strip() or "local",log_level=level,data_dir=_path_env("VAIDH_DATA_DIR",runtime/"data"),database_path=_path_env("VAIDH_DATABASE_PATH",runtime/"data"/"vaidh.sqlite3"),artifacts_dir=_path_env("VAIDH_ARTIFACTS_DIR",runtime/"artifacts"),logs_dir=_path_env("VAIDH_LOGS_DIR",runtime/"logs"),max_upload_bytes=_positive_int_env("VAIDH_MAX_UPLOAD_BYTES",30*1024*1024))
def _path_env(name: str, default: Path) -> Path:
    value=os.getenv(name); return Path(value).expanduser().resolve() if value else default.resolve()

def _positive_int_env(name: str, default: int) -> int:
    raw=os.getenv(name)
    if raw is None: return default
    try: value=int(raw)
    except ValueError as exc: raise ValueError(f"{name} must be a positive integer") from exc
    if value<=0 or value>30*1024*1024: raise ValueError(f"{name} must be between 1 and 31457280 bytes")
    return value
