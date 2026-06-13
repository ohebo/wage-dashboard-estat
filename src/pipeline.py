from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from config import Settings, settings
from src.estat_client import EStatApiError, EStatClient
from src.storage import append_fetch_log, export_csv, save_wage_data
from src.transformer import normalize_stats_data_pages


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def build_dataset_from_sample(config: Settings = settings) -> int:
    meta_path = config.raw_dir / "sample_meta_info.json"
    page_paths = sorted(config.raw_dir.glob("sample_stats_data_page*.json"))
    if not meta_path.exists() or not page_paths:
        raise FileNotFoundError(
            "ダミー JSON が見つかりません。先に scripts/build_sample_dataset.py を実行してください。"
        )

    meta_response = load_json(meta_path)
    pages = [load_json(path) for path in page_paths]
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    df = normalize_stats_data_pages(
        pages=pages,
        meta_response=meta_response,
        stats_data_id=config.sample_stats_data_id,
        fetched_at=fetched_at,
    )
    save_wage_data(
        df,
        database_path=config.database_path,
        source="sample",
        stats_data_id=config.sample_stats_data_id,
        replace=True,
    )
    append_fetch_log(
        config.database_path,
        stats_data_id=config.sample_stats_data_id,
        row_count=len(df),
        success=True,
        message="sample dataset built",
    )
    export_csv(df, config.csv_path)
    return len(df)


def fetch_real_dataset(config: Settings = settings) -> int:
    client = EStatClient(
        app_id=config.app_id,
        base_url=config.api_base_url,
        request_limit=config.request_limit,
        retry_count=config.retry_count,
        timeout_seconds=config.timeout_seconds,
        request_interval_seconds=config.request_interval_seconds,
    )
    stats_data_id = config.stats_data_id or client.discover_first_stats_data_id(
        search_word=config.search_word,
        stats_code=config.stats_code,
    )

    try:
        meta_response = client.get_meta_info(stats_data_id)
        pages = []
        for year in config.target_years:
            # Annual e-Stat time codes are commonly yyyy000000. Pin filters in .env if needed.
            pages.extend(
                client.get_stats_data_pages(
                    stats_data_id,
                    filters={"cdTime": f"{year}000000"},
                )
            )

        df = normalize_stats_data_pages(
            pages=pages,
            meta_response=meta_response,
            stats_data_id=stats_data_id,
        )
        save_wage_data(
            df,
            database_path=config.database_path,
            source="e-stat",
            stats_data_id=stats_data_id,
            replace=True,
        )
        append_fetch_log(
            config.database_path,
            stats_data_id=stats_data_id,
            row_count=len(df),
            success=True,
            message="e-stat fetch completed",
        )
        export_csv(df, config.csv_path)
        return len(df)
    except Exception as exc:
        append_fetch_log(
            config.database_path,
            stats_data_id=stats_data_id,
            row_count=0,
            success=False,
            message=str(exc),
        )
        raise EStatApiError(str(exc)) from exc
