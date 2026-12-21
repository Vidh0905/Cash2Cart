import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


def _validate_new_password(value: str) -> str:
    if not re.search(r"[a-z]", value):
        raise ValueError("Password must contain a lowercase letter")

    if not re.search(r"[A-Z]", value):
        raise ValueError("Password must contain an uppercase letter")

    if not re.search(r"\d", value):
        raise ValueError("Password must contain a number")

    if not re.search(r"[^a-zA-Z0-9]", value):
        raise ValueError("Password must contain a special character")

    return value


class Creds(BaseModel):
    """Login credentials. Keep compatible with existing accounts."""

    email: str = Field(max_length=255)
    password: str = Field(min_length=1, max_length=128)


class SignupCreds(BaseModel):
    """Credentials for creating a new account."""

    email: str = Field(max_length=255)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_new_password(value)


class Forgot(BaseModel):
    email: str = Field(max_length=255)


class Reset(BaseModel):
    token: str = Field(max_length=2000)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_new_password(value)


class AuthOut(BaseModel):
    # token only present when EXPOSE_TOKEN=on (tests / API clients). Browser uses the httpOnly cookie.
    token: str | None = None
    email: str


class OkOut(BaseModel):
    ok: bool = True


class MeOut(BaseModel):
    email: str


class StatusOut(BaseModel):
    sales: bool
    inventory: bool
    expenses: bool
    stock_history: bool = False
    products: bool = False


class DemoOut(BaseModel):
    ok: bool
    rows: int


class UploadOut(BaseModel):
    kind: str
    rows: int
    report: dict


class Action(BaseModel):
    level: Literal["danger", "warn", "info"]
    text: str


class PlanRow(BaseModel):
    sku: str
    name: str | None = None
    category: str | None = None
    status: Literal["critical", "reorder", "overstock", "ok"]
    stock: float
    daily_demand: float
    lead_time_days: int
    safety_stock: float
    reorder_point: float
    eoq: float
    days_cover: float
    stockout_date: str | None
    order_qty: int
    order_cost: float
    abc: str | None = None
    xyz: str | None = None
    order_adjusted: bool = False
    dead_stock_action: str | None = None
    cash_freed: float = 0.0


class DashboardOut(BaseModel):
    meta: dict
    summary: dict
    alerts: list[str]
    runway_days: int | None
    actions: list[Action]
    po: dict
    expense_per_day: float
    sales: dict
    cashflow: dict
    inventory: list[PlanRow]
    inventory_counts: dict[str, int]
    warnings: list[str] = []
    inventory_missing: bool = False
    censored_days: int = 0
    promo: dict | None = None
    festivals_upcoming: list[dict] = []


class SkuOut(BaseModel):
    sku: str
    name: str | None = None
    censored_days: int = 0
    method: str
    sigma: float
    hist_dates: list[str]
    hist: list[float]
    dates: list[str]
    fc: list[float]
    explain: dict


class JobOut(BaseModel):
    id: int
    kind: str
    status: Literal["queued", "running", "done", "failed"]
    progress: float = 0.0
    message: str | None = None
    result: dict | None = None
    error: str | None = None
    created: str | None = None
    finished: str | None = None


class ImportSource(BaseModel):
    key: str
    label: str
