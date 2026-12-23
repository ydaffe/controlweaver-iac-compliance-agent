"""Data types shared by the scanner, the agent and the API."""

from __future__ import annotations

import hashlib
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, computed_field


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return list(Severity).index(self)


class Platform(StrEnum):
    TERRAFORM = "terraform"
    KUBERNETES = "kubernetes"
    DOCKERFILE = "dockerfile"


class Resource(BaseModel):
    """One configured thing: a Terraform block, a Kubernetes object, or a Dockerfile."""

    platform: Platform
    type: str
    name: str
    path: str
    line: int
    body: Any
    editable: bool = True

    @property
    def address(self) -> str:
        return f"{self.type}.{self.name}"


class Finding(BaseModel):
    rule_id: str
    title: str
    severity: Severity
    platform: Platform
    address: str
    path: str
    line: int
    evidence: str
    rationale: str
    editable: bool = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def id(self) -> str:
        """Stable across runs: excludes the line number, which moves as files change."""
        key = "|".join((self.rule_id, self.path, self.address))
        return hashlib.sha256(key.encode()).hexdigest()[:12]
