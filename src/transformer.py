from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import pandas as pd


MISSING_MARKERS = {"", "-", "...", "***", "X", "x", "NA", "N/A", "－"}
EXPECTED_COLUMNS = [
    "stats_data_id",
    "year",
    "metric",
    "value",
    "unit",
    "occupation",
    "age",
    "sex",
    "region",
    "company_size",
    "tenure",
    "fetched_at",
]


def ensure_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def normalize_stats_data_pages(
    pages: list[dict[str, Any]],
    meta_response: dict[str, Any] | None = None,
    stats_data_id: str | None = None,
    fetched_at: str | None = None,
) -> pd.DataFrame:
    """Normalize e-Stat VALUE records into one-observation-per-row data."""
    if not pages:
        raise ValueError("統計データのページが空です。")

    fetched_at = fetched_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    class_maps, dimension_names = build_class_maps([meta_response, *pages])
    roles = infer_dimension_roles(dimension_names)

    rows: list[dict[str, Any]] = []
    for page in pages:
        page_stats_data_id = stats_data_id or extract_table_id(page)
        values = extract_values(page)
        if not values:
            continue

        for value_item in values:
            if not isinstance(value_item, dict):
                continue

            row: dict[str, Any] = {
                "stats_data_id": page_stats_data_id,
                "fetched_at": fetched_at,
            }
            raw_value = extract_value_text(value_item)
            row["value"] = raw_value
            row["unit"] = value_item.get("@unit")

            # e-Stat dimensions are stored as attributes such as @tab, @cat01 and @area.
            for key, code in value_item.items():
                if not key.startswith("@") or key == "@unit":
                    continue
                dimension_id = key[1:]
                role = roles.get(dimension_id, dimension_id)
                code_text = str(code)
                class_item = class_maps.get(dimension_id, {}).get(code_text, {})
                label = class_item.get("name") or code_text

                row[f"{role}_code"] = code_text
                if role == "year":
                    row["year"] = extract_year(label) or extract_year(code_text)
                elif role == "metric":
                    row["metric"] = label
                    row["unit"] = row["unit"] or class_item.get("unit")
                else:
                    row[role] = label

            rows.append(row)

    if not rows:
        raise ValueError("統計データに VALUE 行がありません。")

    df = pd.DataFrame(rows)
    df["value"] = parse_numeric_series(df["value"])
    df = df.dropna(subset=["value"]).copy()

    defaults = {
        "occupation": "職種計",
        "age": "年齢計",
        "sex": "男女計",
        "region": "全国",
        "company_size": "企業規模計",
        "tenure": "勤続年数計",
        "unit": "",
    }
    for column, default in defaults.items():
        if column not in df:
            df[column] = default
        df[column] = df[column].fillna(default)

    for column in EXPECTED_COLUMNS:
        if column not in df:
            df[column] = pd.NA

    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["year"]).copy()
    df["year"] = df["year"].astype(int)

    sort_columns = ["year", "metric", "region", "occupation", "age", "sex"]
    return df.sort_values(sort_columns).reset_index(drop=True)


def build_class_maps(
    payloads: list[dict[str, Any] | None],
) -> tuple[dict[str, dict[str, dict[str, str]]], dict[str, str]]:
    class_maps: dict[str, dict[str, dict[str, str]]] = {}
    dimension_names: dict[str, str] = {}

    for payload in payloads:
        for class_obj in extract_class_objects(payload):
            dimension_id = str(class_obj.get("@id") or class_obj.get("id") or "")
            if not dimension_id:
                continue
            dimension_names[dimension_id] = str(class_obj.get("@name") or dimension_id)
            class_maps.setdefault(dimension_id, {})

            for item in ensure_list(class_obj.get("CLASS")):
                if not isinstance(item, dict):
                    continue
                code = str(item.get("@code") or item.get("code") or "")
                if not code:
                    continue
                class_maps[dimension_id][code] = {
                    "name": str(item.get("@name") or item.get("name") or code),
                    "unit": str(item.get("@unit") or item.get("unit") or ""),
                    "level": str(item.get("@level") or item.get("level") or ""),
                }

    return class_maps, dimension_names


def extract_class_objects(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not payload:
        return []
    containers = []
    for root_key in ("GET_META_INFO", "GET_STATS_DATA"):
        root = payload.get(root_key)
        if not isinstance(root, dict):
            continue
        containers.extend(
            [
                root.get("METADATA_INF"),
                root.get("STATISTICAL_DATA"),
            ]
        )

    class_objects: list[dict[str, Any]] = []
    for container in containers:
        if not isinstance(container, dict):
            continue
        class_inf = container.get("CLASS_INF")
        if not isinstance(class_inf, dict):
            continue
        for class_obj in ensure_list(class_inf.get("CLASS_OBJ")):
            if isinstance(class_obj, dict):
                class_objects.append(class_obj)
    return class_objects


def infer_dimension_roles(dimension_names: dict[str, str]) -> dict[str, str]:
    roles: dict[str, str] = {"time": "year", "area": "region", "tab": "metric"}
    keyword_roles = [
        ("occupation", ("職種", "職業", "職名")),
        ("age", ("年齢", "年令")),
        ("sex", ("性", "男女")),
        ("region", ("地域", "都道府県", "所在地")),
        ("company_size", ("企業規模", "事業所規模")),
        ("tenure", ("勤続", "経験年数")),
        ("metric", ("表章", "指標", "事項")),
    ]
    assigned = set(roles.values())

    for dimension_id, name in dimension_names.items():
        if dimension_id in roles:
            continue
        for role, keywords in keyword_roles:
            if role in assigned and role not in {"metric", "region"}:
                continue
            if any(keyword in name for keyword in keywords):
                roles[dimension_id] = role
                assigned.add(role)
                break
    return roles


def extract_values(payload: dict[str, Any]) -> list[dict[str, Any]]:
    statistical_data = payload.get("GET_STATS_DATA", {}).get("STATISTICAL_DATA", {})
    data_inf = statistical_data.get("DATA_INF", {})
    return [item for item in ensure_list(data_inf.get("VALUE")) if isinstance(item, dict)]


def extract_table_id(payload: dict[str, Any]) -> str:
    table_inf = payload.get("GET_STATS_DATA", {}).get("STATISTICAL_DATA", {}).get("TABLE_INF", {})
    return str(table_inf.get("@id") or table_inf.get("id") or "")


def extract_value_text(value_item: dict[str, Any]) -> Any:
    for key in ("$", "#text", "value", "VALUE"):
        if key in value_item:
            return value_item[key]
    return None


def extract_year(value: str | None) -> int | None:
    if value is None:
        return None
    match = re.search(r"(19|20)\d{2}", str(value))
    if not match:
        return None
    return int(match.group(0))


def parse_numeric_series(series: pd.Series) -> pd.Series:
    cleaned = (
        series.astype("string")
        .str.strip()
        .str.replace(",", "", regex=False)
        .replace(list(MISSING_MARKERS), pd.NA)
    )
    return pd.to_numeric(cleaned, errors="coerce")
