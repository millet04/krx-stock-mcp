from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

import aiohttp

from src.utils import LOGGER, RESULT_LIMIT
from src.settings import ApiSettings


class KrxApiError(Exception):
    def __init__(self, error_type: str, message: str):
        self.error_type = error_type
        self.message = message
        super().__init__(message)


class KrxStockClient:
    PRICE_URL = "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V3/getStockPriceInfo_V3"
    INFO_URL = "https://apis.data.go.kr/1160100/GetKrxListedInfoService_V3/getItemInfo_V3"
    TIMEOUT = 30

    def __init__(self, settings: ApiSettings | None = None):
        self.settings = settings or ApiSettings.from_values({})

    async def fetch_price(self, params: dict[str, Any]) -> dict[str, Any]:
        return await self._request(self.PRICE_URL, params)

    async def fetch_info(self, params: dict[str, Any]) -> dict[str, Any]:
        return await self._request(self.INFO_URL, params)

    async def _request(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        if self.settings.mode == "mock":
            return self._mock_response(url)
        if not self.settings.api_key:
            raise KrxApiError("AUTHENTICATION_ERROR", "API_KEY is required when api mode is enabled")
        try:
            LOGGER.info("[KRX API] request started endpoint=%s params=%s", url, _safe_params(params))
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=self.settings.timeout) as response:
                    LOGGER.info("[KRX API] response received status=%s endpoint=%s", response.status, url)
                    if response.status in {401, 403}:
                        raise KrxApiError("AUTHENTICATION_ERROR", "API authentication failed")
                    if response.status >= 400:
                        raise KrxApiError("HTTP_ERROR", f"API returned HTTP {response.status}")
                    try:
                        data = await response.json()
                    except (aiohttp.ContentTypeError, ValueError) as exc:
                        raise KrxApiError("RESPONSE_PARSE_ERROR", "API response is not valid JSON") from exc
        except KrxApiError:
            raise
        except asyncio.TimeoutError as exc:
            LOGGER.error("[KRX API] timeout endpoint=%s", url)
            raise KrxApiError("TIMEOUT_ERROR", "API response timed out") from exc
        except aiohttp.ClientError as exc:
            LOGGER.error("[KRX API] HTTP error endpoint=%s", url)
            raise KrxApiError("HTTP_ERROR", "API request failed") from exc

        return self._parse_response(data)

    @staticmethod
    def _mock_response(url: str) -> dict[str, Any]:
        filename = "stock_price.json" if "GetStockSecuritiesInfoService" in url else "stock_info.json"
        path = Path(__file__).parent / "mock_data" / filename
        try:
            return KrxStockClient._parse_response(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError) as exc:
            raise KrxApiError("INTERNAL_ERROR", "Mock API fixture could not be loaded") from exc

    @staticmethod
    def _parse_response(data: dict[str, Any]) -> dict[str, Any]:
        response = data.get("response")
        if not isinstance(response, dict):
            raise KrxApiError("RESPONSE_PARSE_ERROR", "API response does not contain response")
        header = response.get("header", {})
        if str(header.get("resultCode", "00")) != "00":
            raise KrxApiError("UPSTREAM_ERROR", str(header.get("resultMsg", "API returned an error")))
        body = response.get("body", {})
        if not isinstance(body, dict):
            raise KrxApiError("RESPONSE_PARSE_ERROR", "API response does not contain body")
        raw_items_container = body.get("items") or {}
        if not isinstance(raw_items_container, dict):
            raise KrxApiError("RESPONSE_PARSE_ERROR", "API items has an unexpected format")
        raw_items = raw_items_container.get("item", [])
        if isinstance(raw_items, dict):
            raw_items = [raw_items]
        if not isinstance(raw_items, list):
            raise KrxApiError("RESPONSE_PARSE_ERROR", "API items has an unexpected format")
        return {
            "items": raw_items[:RESULT_LIMIT],
            "total_count": int(body.get("totalCount", len(raw_items))),
            "returned_count": min(len(raw_items), RESULT_LIMIT),
            "page_no": int(body.get("pageNo", 1)),
            "num_of_rows": int(body.get("numOfRows", RESULT_LIMIT)),
        }

    def build_params(self, query: dict[str, Any], include_market: bool = True) -> dict[str, Any]:
        params = {
            "serviceKey": self.settings.api_key or os.getenv("API_KEY", ""),
            "resultType": "json",
            "pageNo": 1,
            "numOfRows": RESULT_LIMIT,
        }
        mapping = {
            "begin_date": "beginBasDt",
            "end_date": "endBasDt",
            "begin_vs": "beginVs",
            "end_vs": "endVs",
            "begin_flt_rt": "beginFltRt",
            "end_flt_rt": "endFltRt",
            "begin_trqu": "beginTrqu",
            "end_trqu": "endTrqu",
            "begin_tr_prc": "beginTrPrc",
            "end_tr_prc": "endTrPrc",
            "begin_lstg_st_cnt": "beginLstgStCnt",
            "begin_mrkt_tot_amt": "beginMrktTotAmt",
            "end_mrkt_tot_amt": "endMrktTotAmt",
        }
        for source, target in mapping.items():
            if query.get(source) not in (None, ""):
                params[target] = query[source]
        if include_market and query.get("market"):
            params["mrktCls"] = query["market"]
        if query.get("ticker"):
            params["srtnCd"] = query["ticker"]
        if query.get("isin"):
            params["isinCd"] = query["isin"]
        if query.get("stock"):
            params["likeItmsNm"] = query["stock"]
        return params


def _safe_params(params: dict[str, Any]) -> dict[str, Any]:
    safe = dict(params)
    if "serviceKey" in safe:
        safe["serviceKey"] = "<redacted>"
    return safe
