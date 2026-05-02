from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class LogStep(BaseModel):
    api_name: str
    status: Literal["started", "completed", "warning", "error", "info"]
    evidence: list[str] = Field(default_factory=list)


class LogSummary(BaseModel):
    flow_apis: list[str] = Field(default_factory=list)
    candidate_failure_apis: list[str] = Field(default_factory=list)
    primary_failure_api: str = "unknown"
    failure_domain: Literal["traffic", "protocol", "generic"] = "generic"
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    asks_for_input: list[str] = Field(default_factory=list)


class RetrievedContext(BaseModel):
    source: str
    title: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class RCAResponse(BaseModel):
    verdict: Literal["workflow_issue", "parameter_issue", "api_bug", "needs_more_input", "inconclusive"]
    confidence: float = Field(ge=0.0, le=1.0)
    primary_failure_api: str
    failure_domain: Literal["traffic", "protocol", "generic"]
    root_cause: str
    evidence: list[str] = Field(default_factory=list)
    workflow_assessment: str
    parameter_assessment: str
    code_assessment: str
    requested_inputs: list[str] = Field(default_factory=list)
    recommended_next_steps: list[str] = Field(default_factory=list)
    memory_summary: str


class MemoryEntry(BaseModel):
    issue_fingerprint: str
    api_name: str
    failure_domain: str
    verdict: str
    root_cause: str
    evidence: list[str] = Field(default_factory=list)
    resolution: list[str] = Field(default_factory=list)
    corrected: bool = False
    supersedes: list[str] = Field(default_factory=list)
