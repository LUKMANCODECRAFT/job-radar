from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    title: str
    company: str
    location: str
    url: str
    snippet: str
    posted_text: str
    matched_keyword: str
    first_seen: datetime
    saved: bool
    notified: bool


class JobPage(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int


class JobPatch(BaseModel):
    saved: bool


class KeywordIn(BaseModel):
    term: str = Field(min_length=2, max_length=200)

    @field_validator("term")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Keyword is too short")
        return v


class KeywordPatch(BaseModel):
    active: bool


class KeywordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    term: str
    active: bool


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trigger: str
    started_at: datetime
    finished_at: datetime | None
    status: str
    found: int
    new: int
    alerts_sent: int
    errors: str


class DayCount(BaseModel):
    day: str
    count: int


class StatsOut(BaseModel):
    total_jobs: int
    new_24h: int
    new_7d: int
    saved: int
    active_keywords: int
    by_source: dict[str, int]
    per_day: list[DayCount]
    last_run: RunOut | None
    next_run: datetime | None
    running: bool


class SettingsOut(BaseModel):
    telegram_enabled: bool
    email_enabled: bool
    sources: list[str]
    interval_minutes: int
    exclude_terms: list[str]
