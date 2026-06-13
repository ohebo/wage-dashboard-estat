# 賃金データ分析ダッシュボード

e-Stat API の「賃金構造基本統計調査」を取得・整形し、保存済み SQLite を Streamlit で可視化するプロジェクトです。取得バッチとダッシュボードは分離しており、画面操作では API を呼びません。

## セットアップ

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## appId なしのデモデータ作成

```powershell
python scripts/build_sample_dataset.py
streamlit run app.py
```

`data/raw/` に e-Stat 応答を模した JSON、`data/processed/` に SQLite と CSV が生成されます。

## e-Stat から取得する場合

`.env.example` を参考に `.env` を作成します。appId はコミットしないでください。

```env
ESTAT_APP_ID=
ESTAT_STATS_DATA_ID=
ESTAT_TARGET_YEARS=2024
```

```powershell
python scripts/fetch_estat.py
streamlit run app.py
```

`ESTAT_STATS_DATA_ID` が空の場合は、`getStatsList` で「賃金構造基本統計調査」を検索し、最初に見つかった統計表IDを使います。実運用では対象表を確認して `ESTAT_STATS_DATA_ID` に固定してください。

## データ設計

- `wages`: ロング形式の分析データ
- `dataset_info`: 取得元、統計表ID、更新時刻
- `fetch_logs`: 取得・生成ログ

主な列は `year`, `metric`, `value`, `unit`, `occupation`, `age`, `sex`, `region`, `company_size`, `tenure` です。
