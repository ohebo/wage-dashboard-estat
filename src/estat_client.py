from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import requests


ROOT_KEYS = {
    "getStatsList": "GET_STATS_LIST",
    "getMetaInfo": "GET_META_INFO",
    "getStatsData": "GET_STATS_DATA",
}


class EStatApiError(RuntimeError):
    """Raised when e-Stat returns an error response or cannot be reached."""


def _ensure_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _nested(payload: dict[str, Any], path: tuple[str, ...]) -> Any:
    current: Any = payload
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


@dataclass
class EStatClient:
    app_id: str
    base_url: str
    request_limit: int = 100000
    retry_count: int = 3
    timeout_seconds: int = 30
    request_interval_seconds: float = 0.5

    def __post_init__(self) -> None:
        if not self.app_id:
            raise EStatApiError("ESTAT_APP_ID が未設定です。.env または環境変数に設定してください。")
        self.session = requests.Session()
        self.base_url = self.base_url.rstrip("/")

    def get_stats_list(self, search_word: str, stats_code: str) -> list[dict[str, Any]]:
        """Search statistical tables and return all pages."""
        pages: list[dict[str, Any]] = []
        start_position: str | None = None

        while True:
            params: dict[str, Any] = {
                "searchWord": search_word,
                "statsCode": stats_code,
                "limit": self.request_limit,
                "explanationGetFlg": "N",
            }
            if start_position:
                params["startPosition"] = start_position

            payload = self._request("getStatsList", params)
            pages.append(payload)
            start_position = self._extract_next_key(payload, "GET_STATS_LIST")
            if not start_position:
                break

        return pages

    def get_meta_info(self, stats_data_id: str) -> dict[str, Any]:
        return self._request(
            "getMetaInfo",
            {"statsDataId": stats_data_id, "explanationGetFlg": "N"},
        )

    def get_stats_data_pages(
        self, stats_data_id: str, filters: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Fetch all rows using startPosition/NEXT_KEY pagination."""
        pages: list[dict[str, Any]] = []
        start_position: str | None = None

        while True:
            params: dict[str, Any] = {
                "statsDataId": stats_data_id,
                "limit": self.request_limit,
                "metaGetFlg": "N",
                "explanationGetFlg": "N",
                "annotationGetFlg": "N",
            }
            if filters:
                params.update(filters)
            if start_position:
                params["startPosition"] = start_position

            payload = self._request("getStatsData", params)
            pages.append(payload)
            start_position = self._extract_next_key(payload, "GET_STATS_DATA")
            if not start_position:
                break

        return pages

    def discover_first_stats_data_id(self, search_word: str, stats_code: str) -> str:
        """Pick the first table ID returned by getStatsList.

        Real wage survey tables vary by year and table. Users can pin
        ESTAT_STATS_DATA_ID when they want a specific table.
        """
        pages = self.get_stats_list(search_word=search_word, stats_code=stats_code)
        for page in pages:
            table_infos = _ensure_list(
                _nested(page, ("GET_STATS_LIST", "DATALIST_INF", "TABLE_INF"))
            )
            for table in table_infos:
                stats_data_id = table.get("@id") or table.get("id")
                if stats_data_id:
                    return str(stats_data_id)
        raise EStatApiError("getStatsList で統計表IDを特定できませんでした。")

    def _request(self, function: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/{function}"
        request_params = {"appId": self.app_id, "lang": "J", **params}
        root_key = ROOT_KEYS[function]
        last_error: Exception | None = None

        for attempt in range(1, self.retry_count + 1):
            try:
                response = self.session.get(url, params=request_params, timeout=self.timeout_seconds)
                response.raise_for_status()
                payload = response.json()
                self._raise_for_api_error(payload, root_key)
                time.sleep(self.request_interval_seconds)
                return payload
            except (requests.RequestException, ValueError, EStatApiError) as exc:
                last_error = exc
                if attempt == self.retry_count:
                    break
                time.sleep(self.request_interval_seconds * attempt)

        raise EStatApiError(f"e-Stat API の呼び出しに失敗しました: {last_error}")

    @staticmethod
    def _raise_for_api_error(payload: dict[str, Any], root_key: str) -> None:
        result = _nested(payload, (root_key, "RESULT")) or {}
        status = str(result.get("STATUS", "0"))
        if status in {"0", "00"}:
            return
        message = (
            result.get("ERROR_MSG")
            or result.get("MESSAGE")
            or result.get("ERROR_MSG_J")
            or "不明な API エラー"
        )
        raise EStatApiError(f"e-Stat API エラー STATUS={status}: {message}")

    @staticmethod
    def _extract_next_key(payload: dict[str, Any], root_key: str) -> str | None:
        candidate_paths = (
            (root_key, "STATISTICAL_DATA", "RESULT_INF", "NEXT_KEY"),
            (root_key, "DATALIST_INF", "RESULT_INF", "NEXT_KEY"),
        )
        for path in candidate_paths:
            value = _nested(payload, path)
            if value not in (None, "", "0", 0):
                return str(value)
        return None
