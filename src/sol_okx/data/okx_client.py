"""Rate-limited client for public OKX v5 historical market data.

Only public GET endpoints are used. No credentials or trading actions.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests


class OKXAPIError(RuntimeError):
    pass


class OKXPublicClient:
    def __init__(
        self,
        base_url: str = "https://www.okx.com",
        request_interval: float = 0.15,
        timeout: float = 20.0,
        max_retries: int = 5,
        backoff_seconds: float = 1.0,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.request_interval = max(0.15, float(request_interval))
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.session = session or requests.Session()
        self._last_request_at = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        wait = self.request_interval - elapsed
        if wait > 0:
            time.sleep(wait)

    def _get(self, path: str, params: dict[str, Any]) -> list:
        url = f"{self.base_url}{path}"
        for attempt in range(self.max_retries):
            self._throttle()
            try:
                response = self.session.get(
                    url, params=params, timeout=self.timeout,
                    headers={"User-Agent": "sol-okx-research/0.1"},
                )
                self._last_request_at = time.monotonic()
                if response.status_code == 429 or response.status_code >= 500:
                    raise requests.HTTPError(f"retryable HTTP {response.status_code}")
                response.raise_for_status()
                payload = response.json()
                if payload.get("code") != "0":
                    raise OKXAPIError(
                        f"OKX error code={payload.get('code')} msg={payload.get('msg')}"
                    )
                return payload.get("data", [])
            except (requests.RequestException, ValueError) as exc:
                if attempt + 1 >= self.max_retries:
                    raise OKXAPIError(f"Request failed after retries: {exc}") from exc
                time.sleep(self.backoff_seconds * (2 ** attempt))
        raise OKXAPIError("Unexpected retry loop exit")

    @staticmethod
    def _utc_ms_days_ago(days: int) -> int:
        return int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp() * 1000)

    def fetch_history_candles(
        self,
        inst_id: str,
        bar: str,
        days: int = 180,
        limit: int = 100,
    ) -> list[list[str]]:
        """Fetch complete historical candles, paging backward by the oldest ts."""
        if not 1 <= limit <= 100:
            raise ValueError("Use a conservative page limit from 1 to 100.")
        start_ms = self._utc_ms_days_ago(days)
        rows: dict[int, list[str]] = {}
        after: str | None = None

        while True:
            params: dict[str, Any] = {
                "instId": inst_id,
                "bar": bar,
                "limit": str(limit),
            }
            if after is not None:
                params["after"] = after
            page = self._get("/api/v5/market/history-candles", params)
            if not page:
                break

            page_ts = []
            for row in page:
                if len(row) < 6:
                    continue
                ts = int(row[0])
                page_ts.append(ts)
                # OKX history candle response: ts,o,h,l,c,vol,volCcy,volCcyQuote,confirm
                if ts >= start_ms and str(row[-1]) == "1":
                    rows[ts] = row

            oldest = min(page_ts)
            if oldest <= start_ms or after == str(oldest):
                break
            after = str(oldest)

        return [rows[ts] for ts in sorted(rows)]

    def fetch_history_mark_price_candles(
        self,
        inst_id: str,
        bar: str,
        days: int = 180,
        limit: int = 100,
    ) -> list[list[str]]:
        """Fetch complete OKX historical mark-price candles."""
        if not 1 <= limit <= 100:
            raise ValueError("Use a conservative page limit from 1 to 100.")
        start_ms = self._utc_ms_days_ago(days)
        rows: dict[int, list[str]] = {}
        after: str | None = None

        while True:
            params: dict[str, Any] = {
                "instId": inst_id,
                "bar": bar,
                "limit": str(limit),
            }
            if after is not None:
                params["after"] = after
            page = self._get("/api/v5/market/history-mark-price-candles", params)
            if not page:
                break

            page_ts = []
            for row in page:
                if len(row) < 6:
                    continue
                ts = int(row[0])
                page_ts.append(ts)
                if ts >= start_ms and str(row[-1]) == "1":
                    rows[ts] = row

            oldest = min(page_ts)
            if oldest <= start_ms or after == str(oldest):
                break
            after = str(oldest)

        return [rows[ts] for ts in sorted(rows)]

    def fetch_funding_history(
        self,
        inst_id: str,
        days: int = 180,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Fetch historical funding records using OKX's backward cursor."""
        start_ms = self._utc_ms_days_ago(days)
        records: dict[int, dict[str, Any]] = {}
        after: str | None = None

        while True:
            params: dict[str, Any] = {"instId": inst_id, "limit": str(limit)}
            if after is not None:
                params["after"] = after
            page = self._get("/api/v5/public/funding-rate-history", params)
            if not page:
                break
            timestamps = []
            for item in page:
                ts = int(item.get("fundingTime", 0))
                timestamps.append(ts)
                if ts >= start_ms:
                    records[ts] = item
            oldest = min(timestamps) if timestamps else 0
            if not oldest or oldest <= start_ms or after == str(oldest):
                break
            after = str(oldest)

        return [records[ts] for ts in sorted(records)]
