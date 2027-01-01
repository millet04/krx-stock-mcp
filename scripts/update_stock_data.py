"""Update the local stock resolver data from the Version 3 APIs.

The script keeps the existing resolver file formats and merges the latest
records into them. Set API_KEY before running, or pass --api-key explicitly.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp


PRICE_URL = "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V3/getStockPriceInfo_V3"
INFO_URL = "https://apis.data.go.kr/1160100/GetKrxListedInfoService_V3/getItemInfo_V3"
RESULT_LIMIT = 9999
KST = ZoneInfo("Asia/Seoul")


MARKET_FILES = {
    "KOSPI": "kospi",
    "KOSDAQ": "kosdaq",
    "KONEX": "konex",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Update local KRX stock data")
    parser.add_argument("--date", help="API base date in YYYYMMDD format")
    parser.add_argument("--api-key", help="KRX API key; API_KEY is used when omitted")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-backup", action="store_true")
    return parser.parse_args()


def validate_date(value: str) -> str:
    try:
        datetime.strptime(value, "%Y%m%d")
    except ValueError as exc:
        raise ValueError("--date must use YYYYMMDD format") from exc
    return value


def latest_available_weekday() -> date:
    today = datetime.now(KST).date()
    if today.weekday() == 0:
        return today - timedelta(days=3)
    if today.weekday() >= 5:
        return today - timedelta(days=today.weekday() - 4)
    return today - timedelta(days=1)


def build_api_params(api_key: str, base_date: str) -> dict[str, Any]:
    return {
        "serviceKey": api_key,
        "resultType": "json",
        "pageNo": 1,
        "numOfRows": RESULT_LIMIT,
        "beginBasDt": base_date,
        "endBasDt": base_date,
    }


async def call_api(url: str, params: dict[str, Any]) -> dict[str, Any]:
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params, timeout=30) as response:
            response.raise_for_status()
            data = await response.json()

    response_data = data.get("response", {})
    header = response_data.get("header", {})
    if str(header.get("resultCode", "00")) != "00":
        message = header.get("resultMsg", "Unknown API error")
        raise RuntimeError(f"API error: {message}")

    body = response_data.get("body", {})
    items_container = body.get("items") or {}
    raw_items = items_container.get("item", [])
    if isinstance(raw_items, dict):
        raw_items = [raw_items]
    if not isinstance(raw_items, list):
        raise RuntimeError("API response items has an unexpected format")
    return {
        "items": raw_items[:RESULT_LIMIT],
        "total_count": int(body.get("totalCount", len(raw_items))),
        "returned_count": min(len(raw_items), RESULT_LIMIT),
    }


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError(f"Expected an object in {path}")
    return data


def save_json(path: Path, data: dict[str, Any]) -> None:
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    temporary_path.replace(path)


def backup(path: Path) -> None:
    if path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))


def normalize_ticker(value: Any) -> str:
    return str(value or "").removeprefix("A")


def info_record_to_legacy(record: dict[str, Any]) -> tuple[str, dict[str, str]] | None:
    name = str(record.get("itmsNm") or "").strip()
    ticker = normalize_ticker(record.get("srtnCd"))
    isin = str(record.get("isinCd") or "").strip()
    if not name or not ticker or not isin:
        return None
    return name, {
        "standard_code": isin,
        "short_code": ticker,
        "name_kor": name,
        "name_eng": str(record.get("corpNm") or ""),
        "name_abbr": name,
    }


def merge_info(existing: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any]:
    merged = dict(existing)
    by_isin = {
        str(value.get("standard_code")): key
        for key, value in merged.items()
        if isinstance(value, dict) and value.get("standard_code")
    }
    by_ticker = {
        str(value.get("short_code")): key
        for key, value in merged.items()
        if isinstance(value, dict) and value.get("short_code")
    }
    for record in records:
        converted = info_record_to_legacy(record)
        if converted is None:
            continue
        name, value = converted
        old_key = by_isin.get(value["standard_code"]) or by_ticker.get(value["short_code"])
        if old_key and old_key != name:
            merged.pop(old_key, None)
        merged[name] = value
        by_isin[value["standard_code"]] = name
        by_ticker[value["short_code"]] = name
    return dict(sorted(merged.items(), key=lambda item: item[0]))


def merge_price(existing: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, str]:
    merged = {str(key): str(value) for key, value in existing.items()}
    by_ticker = {value: key for key, value in merged.items()}
    for record in records:
        name = str(record.get("itmsNm") or "").strip()
        ticker = normalize_ticker(record.get("srtnCd"))
        if not name or not ticker:
            continue
        old_key = by_ticker.get(ticker)
        if old_key and old_key != name:
            merged.pop(old_key, None)
        merged[name] = ticker
        by_ticker[ticker] = name
    return dict(sorted(merged.items(), key=lambda item: item[0]))


def partition_by_market(records: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    partitioned: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        market = str(record.get("mrktCtg") or "").upper()
        if market in MARKET_FILES:
            partitioned[MARKET_FILES[market]].append(record)
    return partitioned


async def update(args: argparse.Namespace) -> None:
    api_key = args.api_key or os.getenv("API_KEY", "")
    if not api_key:
        raise RuntimeError("Set API_KEY or pass --api-key before running the updater")
    base_date = validate_date(args.date) if args.date else latest_available_weekday().strftime("%Y%m%d")
    params = build_api_params(api_key, base_date)
    info_result = await call_api(INFO_URL, params)
    price_result = await call_api(PRICE_URL, params)
    if info_result["total_count"] > info_result["returned_count"]:
        print("WARNING: stock-info API returned only part of the available records")
    if price_result["total_count"] > price_result["returned_count"]:
        print("WARNING: stock-price API returned only part of the available records")
    info_by_market = partition_by_market(info_result["items"])
    price_by_market = partition_by_market(price_result["items"])

    for market in MARKET_FILES.values():
        info_path = args.data_dir / f"stock_info_{market}.json"
        price_path = args.data_dir / f"stock_price_{market}.json"
        info_data = merge_info(load_json(info_path), info_by_market.get(market, []))
        price_data = merge_price(load_json(price_path), price_by_market.get(market, []))
        print(f"{market}: info={len(info_data)}, price={len(price_data)}")
        if args.dry_run:
            continue
        if not args.no_backup:
            backup(info_path)
            backup(price_path)
        save_json(info_path, info_data)
        save_json(price_path, price_data)


def main() -> None:
    asyncio.run(update(parse_args()))


if __name__ == "__main__":
    main()
