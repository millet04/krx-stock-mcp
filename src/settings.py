from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ApiSettings:
    mode: str = "mock"
    price_url: str = "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V3/getStockPriceInfo_V3"
    info_url: str = "https://apis.data.go.kr/1160100/GetKrxListedInfoService_V3/getItemInfo_V3"
    timeout: float = 30.0
    api_key: str = ""

    def __post_init__(self) -> None:
        if self.mode not in {"mock", "api"}:
            raise ValueError("api mode must be 'mock' or 'api'")

    @classmethod
    def from_values(cls, values: dict[str, object]) -> ApiSettings:
        data = dict(values)
        if not data.get("api_key"):
            data["api_key"] = os.getenv("API_KEY", "")
        return cls(**data)
