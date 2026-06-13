from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config import settings  # noqa: E402
from src.pipeline import build_dataset_from_sample  # noqa: E402


METRICS = [
    ("01", "所定内給与額", "千円"),
    ("02", "年間賞与その他特別給与額", "千円"),
    ("03", "所定内実労働時間数", "時間"),
    ("04", "労働者数", "人"),
]
AREAS = [("00000", "全国"), ("13000", "東京都"), ("27000", "大阪府")]
OCCUPATIONS = [
    ("000", "職種計"),
    ("101", "システムエンジニア"),
    ("102", "看護師"),
    ("103", "営業職"),
]
AGES = [
    ("A00", "年齢計"),
    ("A20", "20～24歳"),
    ("A30", "30～34歳"),
    ("A40", "40～44歳"),
]
SEXES = [("1", "男性"), ("2", "女性")]
COMPANY_SIZES = [("T", "企業規模計")]
TENURES = [("T", "勤続年数計")]


def class_obj(dimension_id: str, name: str, values: list[tuple[str, str]], unit: str = "") -> dict:
    classes = []
    for code, label in values:
        item = {"@code": code, "@name": label, "@level": "1"}
        if unit:
            item["@unit"] = unit
        classes.append(item)
    return {"@id": dimension_id, "@name": name, "CLASS": classes}


def build_meta_response() -> dict:
    return {
        "GET_META_INFO": {
            "RESULT": {"STATUS": 0, "ERROR_MSG": "正常に終了しました。"},
            "METADATA_INF": {
                "CLASS_INF": {
                    "CLASS_OBJ": [
                        class_obj(
                            "tab",
                            "表章項目",
                            [(code, name) for code, name, _unit in METRICS],
                        ),
                        class_obj(
                            "time",
                            "時間軸",
                            [(f"{year}000000", f"{year}年") for year in settings.sample_years],
                        ),
                        class_obj("area", "地域", AREAS),
                        class_obj("cat01", "職種", OCCUPATIONS),
                        class_obj("cat02", "年齢階級", AGES),
                        class_obj("cat03", "性別", SEXES),
                        class_obj("cat04", "企業規模", COMPANY_SIZES),
                        class_obj("cat05", "勤続年数", TENURES),
                    ]
                }
            },
        }
    }


def sample_value(
    year: int,
    metric_code: str,
    area_code: str,
    occupation_code: str,
    age_code: str,
    sex_code: str,
) -> str:
    job_base = {"000": 305, "101": 390, "102": 345, "103": 360}[occupation_code]
    age_premium = {"A00": 30, "A20": -55, "A30": 20, "A40": 55}[age_code]
    sex_adjustment = {"1": 24, "2": -18}[sex_code]
    area_adjustment = {"00000": 0, "13000": 42, "27000": 14}[area_code]
    year_adjustment = (year - settings.sample_years[0]) * 7
    monthly_wage = job_base + age_premium + sex_adjustment + area_adjustment + year_adjustment

    if (
        year == 2021
        and metric_code == "02"
        and area_code == "27000"
        and occupation_code == "103"
        and age_code == "A20"
        and sex_code == "2"
    ):
        return "***"
    if metric_code == "01":
        return str(monthly_wage)
    if metric_code == "02":
        return str(round(monthly_wage * 3.1))
    if metric_code == "03":
        return str(158 + (3 if occupation_code == "103" else 0) - (1 if sex_code == "2" else 0))
    if metric_code == "04":
        worker_base = {"000": 9500, "101": 1450, "102": 980, "103": 1320}[occupation_code]
        return str(worker_base + (year - settings.sample_years[0]) * 35)
    raise ValueError(metric_code)


def build_values() -> list[dict]:
    metric_units = {code: unit for code, _name, unit in METRICS}
    values = []
    for year, metric, area, occupation, age, sex in product(
        settings.sample_years,
        METRICS,
        AREAS,
        OCCUPATIONS,
        AGES,
        SEXES,
    ):
        metric_code, _metric_name, _unit = metric
        area_code, _area_name = area
        occupation_code, _occupation_name = occupation
        age_code, _age_name = age
        sex_code, _sex_name = sex
        values.append(
            {
                "@tab": metric_code,
                "@time": f"{year}000000",
                "@area": area_code,
                "@cat01": occupation_code,
                "@cat02": age_code,
                "@cat03": sex_code,
                "@cat04": "T",
                "@cat05": "T",
                "@unit": metric_units[metric_code],
                "$": sample_value(
                    year,
                    metric_code,
                    area_code,
                    occupation_code,
                    age_code,
                    sex_code,
                ),
            }
        )
    return values


def build_stats_page(values: list[dict], start: int, end: int, next_key: int | None) -> dict:
    result_inf = {
        "TOTAL_NUMBER": len(values),
        "FROM_NUMBER": start + 1,
        "TO_NUMBER": end,
    }
    if next_key:
        result_inf["NEXT_KEY"] = next_key

    return {
        "GET_STATS_DATA": {
            "RESULT": {"STATUS": 0, "ERROR_MSG": "正常に終了しました。"},
            "STATISTICAL_DATA": {
                "RESULT_INF": result_inf,
                "TABLE_INF": {
                    "@id": settings.sample_stats_data_id,
                    "STAT_NAME": {"@code": settings.stats_code, "$": "賃金構造基本統計調査"},
                    "TITLE": {"$": "ダミー 全国・職種・年齢・性別 賃金データ"},
                },
                "DATA_INF": {"VALUE": values[start:end]},
            },
        }
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    values = build_values()
    midpoint = len(values) // 2
    write_json(settings.raw_dir / "sample_meta_info.json", build_meta_response())
    write_json(settings.raw_dir / "sample_stats_data_page1.json", build_stats_page(values, 0, midpoint, midpoint + 1))
    write_json(settings.raw_dir / "sample_stats_data_page2.json", build_stats_page(values, midpoint, len(values), None))
    row_count = build_dataset_from_sample(settings)
    print(f"sample dataset built: {row_count} rows")


if __name__ == "__main__":
    main()
