"""Validation des donnees recues."""
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Metric = Literal["cpu", "ram", "disk", "latency", "loss",
                 "ping_down", "port_down", "agent_silent"]
Severity = Literal["info", "warning", "critical"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Disk(Strict):
    mount: str = Field(max_length=255)
    pct: float = Field(ge=0, le=100)
    total_gb: float = Field(ge=0)


class CheckIn(Strict):
    kind: Literal["ping", "tcp"]
    target: str = Field(min_length=1, max_length=253)
    port: int | None = Field(None, ge=1, le=65535)
    success: bool
    latency_ms: float | None = Field(None, ge=0)
    loss_pct: float | None = Field(None, ge=0, le=100)


class Report(Strict):
    report_id: str = Field(min_length=8, max_length=64)
    collected_at: AwareDatetime
    os: str = Field(max_length=32)
    interval_s: int = Field(ge=10, le=3600)
    cpu_pct: float = Field(ge=0, le=100)
    ram_pct: float = Field(ge=0, le=100)
    disks: list[Disk] = Field(max_length=32)
    checks: list[CheckIn] = Field(max_length=70)


class AgentCreate(Strict):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[\w .-]+$")


class AgentUpdate(Strict):
    name: str | None = Field(None, min_length=1, max_length=64, pattern=r"^[\w .-]+$")
    enabled: bool | None = None


class RuleCreate(Strict):
    agent_id: int | None = None
    metric: Metric
    threshold: float | None = Field(None, ge=0)
    fail_count: int = Field(3, ge=1, le=100)
    recover_count: int = Field(2, ge=1, le=100)
    cooldown_s: int = Field(900, ge=0, le=86400)
    severity: Severity = "warning"
    enabled: bool = True

    @model_validator(mode="after")
    def threshold_required(self):
        if self.metric in ("cpu", "ram", "disk", "latency", "loss") and self.threshold is None:
            raise ValueError("threshold est obligatoire pour cette mesure")
        return self


class RuleUpdate(Strict):
    threshold: float | None = Field(None, ge=0)
    fail_count: int | None = Field(None, ge=1, le=100)
    recover_count: int | None = Field(None, ge=1, le=100)
    cooldown_s: int | None = Field(None, ge=0, le=86400)
    severity: Severity | None = None
    enabled: bool | None = None
