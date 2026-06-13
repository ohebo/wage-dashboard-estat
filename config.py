from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent


def _load_env_file(path: Path) -> None:
    """Load simple KEY=VALUE lines so local runs work without extra packages."""
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_env_file(PROJECT_ROOT / ".env")


def _years_from_env(value: str) -> tuple[int, ...]:
    years: list[int] = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            years.extend(range(int(start), int(end) + 1))
        else:
            years.append(int(part))
    return tuple(sorted(set(years)))


@dataclass(frozen=True)
class Settings:
    app_id: str = os.getenv("ESTAT_APP_ID", "")
    api_base_url: str = os.getenv(
        "ESTAT_API_BASE_URL", "https://api.e-stat.go.jp/rest/3.0/app/json"
    )
    stats_code: str = "00450091"
    search_word: str = "賃金構造基本統計調査"
    stats_data_id: str = os.getenv("ESTAT_STATS_DATA_ID", "")
    target_years: tuple[int, ...] = field(
        default_factory=lambda: _years_from_env(os.getenv("ESTAT_TARGET_YEARS", "2024"))
    )
    request_limit: int = int(os.getenv("ESTAT_REQUEST_LIMIT", "100000"))
    request_interval_seconds: float = float(os.getenv("ESTAT_REQUEST_INTERVAL", "0.5"))
    retry_count: int = int(os.getenv("ESTAT_RETRY_COUNT", "3"))
    timeout_seconds: int = int(os.getenv("ESTAT_TIMEOUT_SECONDS", "30"))

    data_dir: Path = PROJECT_ROOT / "data"
    raw_dir: Path = PROJECT_ROOT / "data" / "raw"
    processed_dir: Path = PROJECT_ROOT / "data" / "processed"
    database_path: Path = PROJECT_ROOT / "data" / "processed" / "wages.sqlite3"
    csv_path: Path = PROJECT_ROOT / "data" / "processed" / "wages.csv"

    sample_stats_data_id: str = "DUMMY_WAGE_001"
    sample_years: tuple[int, ...] = (2020, 2021, 2022, 2023, 2024)


settings = Settings()
