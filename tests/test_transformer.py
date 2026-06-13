from __future__ import annotations

from src.transformer import normalize_stats_data_pages


def test_normalize_stats_data_pages_maps_codes_and_drops_missing() -> None:
    meta = {
        "GET_META_INFO": {
            "RESULT": {"STATUS": 0},
            "METADATA_INF": {
                "CLASS_INF": {
                    "CLASS_OBJ": [
                        {
                            "@id": "tab",
                            "@name": "表章項目",
                            "CLASS": [{"@code": "01", "@name": "所定内給与額", "@unit": "千円"}],
                        },
                        {
                            "@id": "time",
                            "@name": "時間軸",
                            "CLASS": [{"@code": "2024000000", "@name": "2024年"}],
                        },
                        {
                            "@id": "area",
                            "@name": "地域",
                            "CLASS": [{"@code": "00000", "@name": "全国"}],
                        },
                        {
                            "@id": "cat01",
                            "@name": "職種",
                            "CLASS": [{"@code": "101", "@name": "システムエンジニア"}],
                        },
                        {
                            "@id": "cat02",
                            "@name": "年齢階級",
                            "CLASS": [{"@code": "A30", "@name": "30～34歳"}],
                        },
                        {
                            "@id": "cat03",
                            "@name": "性別",
                            "CLASS": [{"@code": "1", "@name": "男性"}],
                        },
                    ]
                }
            },
        }
    }
    page = {
        "GET_STATS_DATA": {
            "RESULT": {"STATUS": 0},
            "STATISTICAL_DATA": {
                "TABLE_INF": {"@id": "DUMMY"},
                "DATA_INF": {
                    "VALUE": [
                        {
                            "@tab": "01",
                            "@time": "2024000000",
                            "@area": "00000",
                            "@cat01": "101",
                            "@cat02": "A30",
                            "@cat03": "1",
                            "@unit": "千円",
                            "$": "420",
                        },
                        {
                            "@tab": "01",
                            "@time": "2024000000",
                            "@area": "00000",
                            "@cat01": "101",
                            "@cat02": "A30",
                            "@cat03": "1",
                            "@unit": "千円",
                            "$": "***",
                        },
                    ]
                },
            },
        }
    }

    df = normalize_stats_data_pages([page], meta_response=meta, stats_data_id="DUMMY")

    assert len(df) == 1
    row = df.iloc[0]
    assert row["year"] == 2024
    assert row["metric"] == "所定内給与額"
    assert row["occupation"] == "システムエンジニア"
    assert row["age"] == "30～34歳"
    assert row["sex"] == "男性"
    assert row["region"] == "全国"
    assert row["value"] == 420
