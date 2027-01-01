from __future__ import annotations

import json
from pathlib import Path

from rapidfuzz import fuzz, process

from src.utils import LOGGER


MARKET_CODES = {
    "kospi": "stk",
    "코스피": "stk",
    "stk": "stk",
    "kosdaq": "ksq",
    "코스닥": "ksq",
    "ksq": "ksq",
    "konex": "knx",
    "코넥스": "knx",
    "knx": "knx",
}


class StockNameResolver:
    def __init__(self):
        self._names: dict[str, dict[str, str]] = {}
        for market_name, market_code in (("kospi", "stk"), ("kosdaq", "ksq"), ("konex", "knx")):
            self._names[market_code] = self._load(f"data/stock_info_{market_name}.json")

    def resolve(self, stock: str, market: str | None = None) -> tuple[str | None, str | None]:
        codes = [MARKET_CODES[market.lower()]] if market and market.lower() in MARKET_CODES else list(self._names)
        candidates: list[tuple[str, str, float]] = []
        for code in codes:
            names = self._names.get(code, {})
            if not names:
                continue
            exact = names.get(stock.lower())
            if exact:
                return exact, code
            match = process.extractOne(stock.lower(), names.keys(), scorer=fuzz.ratio)
            if match:
                name, score, _ = match
                candidates.append((names[name], code, score))
        if not candidates:
            LOGGER.info("[Resolver] No candidate found for stock=%s", stock)
            return None, None
        ticker, code, _ = max(candidates, key=lambda item: item[2])
        return ticker, code

    @staticmethod
    def _load(path: str) -> dict[str, str]:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        result: dict[str, str] = {}
        for name, value in data.items():
            if isinstance(value, dict):
                ticker = value.get("short_code")
            else:
                ticker = value
            if ticker:
                result[str(name).lower()] = str(ticker).removeprefix("A")
        return result
