from __future__ import annotations

from io import StringIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from config import settings
from src.pipeline import build_dataset_from_sample
from src.storage import load_dataset_info, load_wage_data


DIMENSIONS = {
    "year": "年次",
    "occupation": "職種",
    "age": "年齢",
    "sex": "性別",
    "region": "地域",
    "company_size": "企業規模",
    "tenure": "勤続年数",
}


st.set_page_config(page_title="賃金データ分析ダッシュボード", layout="wide")


@st.cache_data(show_spinner=False)
def load_dataset(database_path: str) -> pd.DataFrame:
    df = load_wage_data(Path(database_path))
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["year", "value"]).copy()


def ensure_demo_dataset() -> None:
    if settings.database_path.exists():
        return
    if (settings.raw_dir / "sample_meta_info.json").exists():
        build_dataset_from_sample(settings)


def options(df: pd.DataFrame, column: str) -> list:
    if column not in df:
        return []
    values = [value for value in df[column].dropna().unique().tolist() if value != ""]
    return sorted(values, key=lambda value: str(value))


def default_index(items: list, preferred: str) -> int:
    if preferred in items:
        return items.index(preferred)
    return 0


def select_metric(df: pd.DataFrame, key: str) -> str:
    metrics = options(df, "metric")
    return st.selectbox("指標", metrics, index=default_index(metrics, "所定内給与額"), key=key)


def filter_equal(df: pd.DataFrame, **conditions: str | int) -> pd.DataFrame:
    filtered = df.copy()
    for column, value in conditions.items():
        if value is not None and column in filtered:
            filtered = filtered[filtered[column] == value]
    return filtered


def sort_for_display(df: pd.DataFrame, x_column: str) -> pd.DataFrame:
    if x_column == "year":
        return df.sort_values("year")
    if x_column == "value":
        return df.sort_values("value", ascending=False)
    if x_column in df:
        return df.sort_values(x_column, key=lambda series: series.astype(str))
    return df


def show_downloads(df: pd.DataFrame, fig) -> None:
    csv_buffer = StringIO()
    df.to_csv(csv_buffer, index=False)
    left, right = st.columns([1, 1])
    with left:
        st.download_button(
            "CSV",
            data=csv_buffer.getvalue().encode("utf-8-sig"),
            file_name="wage_view.csv",
            mime="text/csv",
        )
    with right:
        try:
            png_bytes = fig.to_image(format="png", scale=2)
            st.download_button(
                "PNG",
                data=png_bytes,
                file_name="wage_chart.png",
                mime="image/png",
            )
        except Exception:
            st.caption("PNG 出力には kaleido が必要です。")


def render_age_curve(df: pd.DataFrame) -> None:
    metric = select_metric(df, "age_curve_metric")
    year = st.selectbox("年次", options(df, "year"), key="age_curve_year")
    occupation = st.selectbox("職種", options(df, "occupation"), key="age_curve_job")
    region = st.selectbox("地域", options(df, "region"), key="age_curve_region")

    view = filter_equal(df, metric=metric, year=year, occupation=occupation, region=region)
    view = view[view["sex"].isin(["男性", "女性"])]
    view = sort_for_display(view, "age")
    fig = px.line(view, x="age", y="value", color="sex", markers=True, labels=labels())
    st.plotly_chart(fig, width="stretch")
    st.dataframe(view, width="stretch", hide_index=True)
    show_downloads(view, fig)


def render_occupation_ranking(df: pd.DataFrame) -> None:
    metric = select_metric(df, "ranking_metric")
    year = st.selectbox("年次", options(df, "year"), key="ranking_year")
    age = st.selectbox("年齢", options(df, "age"), key="ranking_age")
    region = st.selectbox("地域", options(df, "region"), key="ranking_region")
    sex = st.selectbox("性別", options(df, "sex"), key="ranking_sex")

    view = filter_equal(df, metric=metric, year=year, age=age, region=region, sex=sex)
    view = sort_for_display(view, "value")
    fig = px.bar(view, x="occupation", y="value", color="occupation", labels=labels())
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.dataframe(view, width="stretch", hide_index=True)
    show_downloads(view, fig)


def render_gender_gap(df: pd.DataFrame) -> None:
    metric = select_metric(df, "gap_metric")
    year = st.selectbox("年次", options(df, "year"), key="gap_year")
    region = st.selectbox("地域", options(df, "region"), key="gap_region")
    occupation = st.selectbox("職種", options(df, "occupation"), key="gap_job")

    base = filter_equal(df, metric=metric, year=year, region=region, occupation=occupation)
    base = base[base["sex"].isin(["男性", "女性"])]
    pivot = (
        base.pivot_table(index=["year", "occupation", "age", "region"], columns="sex", values="value", aggfunc="mean")
        .reset_index()
        .dropna(subset=["男性", "女性"])
    )
    pivot["男女差"] = pivot["男性"] - pivot["女性"]
    pivot["女性/男性"] = pivot["女性"] / pivot["男性"] * 100
    pivot = sort_for_display(pivot, "age")
    fig = px.bar(pivot, x="age", y="男女差", color="occupation", labels={**labels(), "男女差": "男女差"})
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pivot, width="stretch", hide_index=True)
    show_downloads(pivot, fig)


def render_region_comparison(df: pd.DataFrame) -> None:
    metric = select_metric(df, "region_metric")
    year = st.selectbox("年次", options(df, "year"), key="region_year")
    occupation = st.selectbox("職種", options(df, "occupation"), key="region_job")
    age = st.selectbox("年齢", options(df, "age"), key="region_age")
    sex = st.selectbox("性別", options(df, "sex"), key="region_sex")

    view = filter_equal(df, metric=metric, year=year, occupation=occupation, age=age, sex=sex)
    view = sort_for_display(view, "value")
    fig = px.bar(view, x="region", y="value", color="region", labels=labels())
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.dataframe(view, width="stretch", hide_index=True)
    show_downloads(view, fig)


def render_trend(df: pd.DataFrame) -> None:
    metric = select_metric(df, "trend_metric")
    occupation = st.selectbox("職種", options(df, "occupation"), key="trend_job")
    age = st.selectbox("年齢", options(df, "age"), key="trend_age")
    sex = st.selectbox("性別", options(df, "sex"), key="trend_sex")
    region = st.selectbox("地域", options(df, "region"), key="trend_region")

    view = filter_equal(df, metric=metric, occupation=occupation, age=age, sex=sex, region=region)
    view = sort_for_display(view, "year")
    fig = px.line(view, x="year", y="value", markers=True, labels=labels())
    st.plotly_chart(fig, width="stretch")
    st.dataframe(view, width="stretch", hide_index=True)
    show_downloads(view, fig)


def render_free_analysis(df: pd.DataFrame) -> None:
    metric = select_metric(df, "free_metric")
    x_column = st.selectbox(
        "横軸",
        list(DIMENSIONS.keys()),
        format_func=lambda column: DIMENSIONS[column],
        index=default_index(list(DIMENSIONS.keys()), "age"),
    )
    color_choices = ["なし", *DIMENSIONS.keys()]
    color_choice = st.selectbox(
        "系列",
        color_choices,
        format_func=lambda column: "なし" if column == "なし" else DIMENSIONS[column],
        index=default_index(color_choices, "sex"),
    )

    view = df[df["metric"] == metric].copy()
    fixed_columns = [column for column in DIMENSIONS if column not in {x_column, color_choice}]
    with st.expander("固定条件", expanded=True):
        for column in fixed_columns:
            values = options(view, column)
            if not values:
                continue
            selected = st.selectbox(DIMENSIONS[column], values, key=f"free_{column}")
            view = view[view[column] == selected]

    group_columns = [x_column]
    if color_choice != "なし" and color_choice != x_column:
        group_columns.append(color_choice)
    view = view.groupby(group_columns, as_index=False)["value"].mean()
    view = sort_for_display(view, x_column)

    if x_column == "year":
        fig = px.line(
            view,
            x=x_column,
            y="value",
            color=None if color_choice == "なし" else color_choice,
            markers=True,
            labels=labels(),
        )
    else:
        fig = px.bar(
            view,
            x=x_column,
            y="value",
            color=None if color_choice == "なし" else color_choice,
            barmode="group",
            labels=labels(),
        )
    st.plotly_chart(fig, width="stretch")
    st.dataframe(view, width="stretch", hide_index=True)
    show_downloads(view, fig)


def labels() -> dict[str, str]:
    return {
        "year": "年次",
        "metric": "指標",
        "value": "値",
        "unit": "単位",
        "occupation": "職種",
        "age": "年齢",
        "sex": "性別",
        "region": "地域",
        "company_size": "企業規模",
        "tenure": "勤続年数",
    }


def main() -> None:
    ensure_demo_dataset()
    try:
        df = load_dataset(str(settings.database_path))
    except Exception as exc:
        st.error(f"データセットを読み込めませんでした: {exc}")
        st.stop()

    dataset_info = load_dataset_info(settings.database_path)
    latest_fetched = df["fetched_at"].dropna().max() if "fetched_at" in df else ""

    st.title("賃金データ分析ダッシュボード")
    top = st.columns(4)
    top[0].metric("行数", f"{len(df):,}")
    top[1].metric("年次", f"{int(df['year'].min())} - {int(df['year'].max())}")
    top[2].metric("取得元", dataset_info.get("source", ""))
    top[3].metric("取得年月", str(latest_fetched)[:10])

    view_name = st.sidebar.selectbox(
        "ビュー",
        [
            "年齢別 賃金カーブ",
            "職種別 賃金ランキング",
            "男女賃金格差",
            "地域別 賃金比較",
            "推移",
            "自由分析",
        ],
    )

    if view_name == "年齢別 賃金カーブ":
        render_age_curve(df)
    elif view_name == "職種別 賃金ランキング":
        render_occupation_ranking(df)
    elif view_name == "男女賃金格差":
        render_gender_gap(df)
    elif view_name == "地域別 賃金比較":
        render_region_comparison(df)
    elif view_name == "推移":
        render_trend(df)
    else:
        render_free_analysis(df)


if __name__ == "__main__":
    main()
