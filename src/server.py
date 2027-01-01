from __future__ import annotations

import json
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.krx_client import KrxApiError, KrxStockClient
from src.resolver import StockNameResolver
from src.schemas.schema import StockQueryRequest
from src.settings import ApiSettings
from src.utils import FutureDateError, LOGGER, RESULT_LIMIT, normalize_date_range


class KrxStockServer:
    def __init__(self, config: Any):
        self.config = config
        self.mcp = FastMCP(config.server_name)
        self.client = KrxStockClient(config.api)
        self.resolver = StockNameResolver()
        self._register_health_route()
        self.register_mcp_primitives()

    def _register_health_route(self) -> None:
        try:
            self.mcp.custom_route("/health", methods=["GET"])(self.health)
        except AttributeError:
            LOGGER.warning("FastMCP version does not support custom routes")

    async def health(self, request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    def register_mcp_primitives(self) -> None:
        @self.mcp.tool(description=self._tool_description("종목정보"))
        async def get_stock_info(request: StockQueryRequest) -> str:
            return await self.get_stock_info(request)

        @self.mcp.tool(description=self._tool_description("주식시세"))
        async def get_stock_price(request: StockQueryRequest) -> str:
            return await self.get_stock_price(request)

    @staticmethod
    def _tool_description(data_type: str) -> str:
        return (
            f"KRX {data_type} 조회 도구입니다. "
            "stock은 종목명이며 API likeItmsNm으로 먼저 검색합니다. "
            "identifier는 6자리 ticker 또는 KR로 시작하는 12자리 ISIN입니다. "
            "begin_date와 end_date는 YYYYMMDD, YYYYMM, MMDD, MM 형식을 지원합니다. "
            "단일 날짜는 두 필드에 같은 값을 입력하세요. "
            "입력된 모든 검색 조건은 AND로 결합됩니다. "
            "응답은 items, total_count, returned_count, is_truncated, limit을 포함합니다."
        )

    async def get_stock_info(self, request: StockQueryRequest) -> str:
        return await self._query(request, self.client.fetch_info, is_price=False)

    async def get_stock_price(self, request: StockQueryRequest) -> str:
        return await self._query(request, self.client.fetch_price, is_price=True)

    async def _query(
        self,
        request: StockQueryRequest,
        fetch: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        is_price: bool,
    ) -> str:
        started_at = time.perf_counter()
        LOGGER.info(
            "[MCP] request started tool=%s request=%s",
            "get_stock_price" if is_price else "get_stock_info",
            _safe_request_log(request),
        )
        try:
            begin_date, end_date = normalize_date_range(request.begin_date, request.end_date)
            query = request.model_dump(exclude_none=True)
            query["begin_date"] = begin_date
            query["end_date"] = end_date
            result = await self._fetch_with_name_fallback(query, fetch, is_price)
            output = self._build_output(result, is_price)
            elapsed_ms = (time.perf_counter() - started_at) * 1000
            LOGGER.info(
                "[MCP] request succeeded tool=%s total_count=%s returned_count=%s truncated=%s elapsed_ms=%.1f result_preview=%s",
                "get_stock_price" if is_price else "get_stock_info",
                output["total_count"],
                output["returned_count"],
                output["is_truncated"],
                elapsed_ms,
                _result_preview(output["items"]),
            )
            return json.dumps(output, ensure_ascii=False)
        except KrxApiError as exc:
            LOGGER.error("[MCP] request failed type=%s message=%s", exc.error_type, exc.message)
            return f"[{exc.error_type}] {exc.message}"
        except FutureDateError as exc:
            LOGGER.error("[MCP] request failed type=FUTURE_DATE_ERROR message=%s", exc)
            return f"[FUTURE_DATE_ERROR] {exc}"
        except ValueError as exc:
            LOGGER.error("[MCP] request failed type=VALIDATION_ERROR message=%s", exc)
            return f"[VALIDATION_ERROR] {exc}"
        except Exception:
            LOGGER.exception("[INTERNAL_ERROR] Stock query failed")
            return "[INTERNAL_ERROR] Server internal error occurred"

    async def _fetch_with_name_fallback(
        self,
        query: dict[str, Any],
        fetch: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        is_price: bool,
    ) -> dict[str, Any]:
        identifier = query.pop("identifier", None)
        if identifier:
            if identifier.startswith("KR"):
                query["isin"] = identifier
            else:
                query["ticker"] = identifier

        if not query.get("stock"):
            return await fetch(self.client.build_params(query, include_market=is_price))

        first_result = await fetch(self.client.build_params(query, include_market=is_price))
        if first_result["items"]:
            return first_result

        ticker, market = self.resolver.resolve(query["stock"], query.get("market"))
        if not ticker:
            return first_result
        fallback_query = dict(query)
        fallback_query.pop("stock", None)
        fallback_query["ticker"] = ticker
        if market and not fallback_query.get("market"):
            fallback_query["market"] = market
        return await fetch(self.client.build_params(fallback_query, include_market=is_price))

    @staticmethod
    def _build_output(result: dict[str, Any], is_price: bool) -> dict[str, Any]:
        items = [_normalize_item(item, is_price) for item in result["items"]]
        total_count = result["total_count"]
        return {
            "items": items,
            "total_count": total_count,
            "returned_count": len(items),
            "is_truncated": total_count > RESULT_LIMIT,
            "limit": RESULT_LIMIT,
        }

    async def run_server(self, kwargs: dict[str, Any]) -> None:
        await self.mcp.run_async(**kwargs)


def _normalize_item(item: dict[str, Any], is_price: bool) -> dict[str, Any]:
    normalized = {}
    for key, value in item.items():
        normalized[_snake_case(key)] = value
    if not is_price and normalized.get("srtn_cd", "").startswith("A"):
        normalized["srtn_cd"] = normalized["srtn_cd"][1:]
    return normalized


def _snake_case(value: str) -> str:
    value = re.sub(r"(?<!^)(?=[A-Z])", "_", value)
    return value.lower()


def _safe_request_log(request: StockQueryRequest) -> dict[str, Any]:
    values = request.model_dump(exclude_none=True)
    return values


def _result_preview(items: list[dict[str, Any]], limit: int = 2) -> list[dict[str, Any]]:
    return items[:limit]
