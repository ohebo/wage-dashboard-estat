from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config import settings  # noqa: E402
from src.estat_client import EStatApiError  # noqa: E402
from src.pipeline import fetch_real_dataset  # noqa: E402


def main() -> int:
    try:
        row_count = fetch_real_dataset(settings)
    except EStatApiError as exc:
        print(f"取得に失敗しました: {exc}")
        return 1
    print(f"e-Stat dataset fetched: {row_count} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
