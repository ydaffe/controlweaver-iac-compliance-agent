"""Kubernetes rules."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ..models import Platform, Resource, Severity
from .base import Context, Hit, rule

K8S = Platform.KUBERNETES
WORKLOADS = (
    "Pod",
    "Deployment",
    "StatefulSet",
    "DaemonSet",
    "ReplicaSet",
    "Job",
    "CronJob",
)


def pod_spec(body: Any) -> Any:
    """The pod spec inside any workload kind."""
    spec = body.get("spec") or {}
    if body.get("kind") == "CronJob":
        spec = (spec.get("jobTemplate") or {}).get("spec") or {}
    if body.get("kind") != "Pod":
        spec = (spec.get("template") or {}).get("spec") or {}
    return spec


def containers(body: Any) -> Iterator[Any]:
    spec = pod_spec(body)
    for key in ("initContainers", "containers"):
        for container in spec.get(key) or []:
            if isinstance(container, dict):
                yield container


def security(container: Any) -> Any:
    return container.get("securityContext") or {}


def at(container: Any, evidence: str) -> Hit:
    line = container.lc.line + 1 if hasattr(container, "lc") else None
    return Hit(evidence, part=f"container/{container.get('name', 'unnamed')}", line=line)


@rule(
    "K8S001",
    "Container runs privileged",
    Severity.CRITICAL,
    K8S,
    WORKLOADS,
    "A privileged container has root access to the node, so its process operates at a far "
    "higher privilege level than its function needs.",
)
def privileged(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        if security(c).get("privileged") is True:
            yield at(c, "securityContext.privileged is true")
