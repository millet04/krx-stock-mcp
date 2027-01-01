from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class StockQueryRequest(BaseModel):
    stock: str | None = Field(default=None, description="종목명")
    identifier: str | None = Field(default=None, description="6자리 ticker 또는 KR ISIN")
    market: str | None = Field(default=None, description="KOSPI, KOSDAQ 또는 KONEX")
    begin_date: str | None = Field(default=None, description="조회 시작일")
    end_date: str | None = Field(default=None, description="조회 종료일")

    begin_vs: str | None = None
    end_vs: str | None = None
    begin_flt_rt: str | None = None
    end_flt_rt: str | None = None
    begin_trqu: str | None = None
    end_trqu: str | None = None
    begin_tr_prc: str | None = None
    end_tr_prc: str | None = None
    begin_lstg_st_cnt: str | None = None
    begin_mrkt_tot_amt: str | None = None
    end_mrkt_tot_amt: str | None = None

    @field_validator("identifier")
    @classmethod
    def validate_identifier(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return value
        if re.fullmatch(r"\d{6}", value):
            return value
        if re.fullmatch(r"KR\d{10}", value):
            return value
        raise ValueError("identifier must be a 6-digit ticker or a 12-character KR ISIN")

    @field_validator(
        "begin_date",
        "end_date",
        "begin_vs",
        "end_vs",
        "begin_flt_rt",
        "end_flt_rt",
        "begin_trqu",
        "end_trqu",
        "begin_tr_prc",
        "end_tr_prc",
        "begin_lstg_st_cnt",
        "begin_mrkt_tot_amt",
        "end_mrkt_tot_amt",
    )
    @classmethod
    def reject_whitespace_only(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> StockQueryRequest:
        for value in (self.begin_date, self.end_date):
            if value is not None:
                _validate_date_format(value)
        return self


def _validate_date_format(value: str) -> None:
    formats = ("%Y%m%d", "%Y%m", "%m%d", "%m")
    if not any(_can_parse(value, fmt) for fmt in formats):
        raise ValueError("date must use YYYYMMDD, YYYYMM, MMDD, or MM format")


def _can_parse(value: str, fmt: str) -> bool:
    try:
        datetime.strptime(value, fmt)
    except ValueError:
        return False
    return True


class ApiItem(BaseModel):
    model_config = {"extra": "allow"}


class ApiListResponse(BaseModel):
    items: list[dict[str, Any]]
    total_count: int
    returned_count: int
    is_truncated: bool
    limit: int = 9999
