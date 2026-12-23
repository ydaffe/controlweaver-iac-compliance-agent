"""Dockerfile rules."""

from __future__ import annotations

from collections.abc import Iterator

from ..models import Platform, Resource, Severity
from .base import Context, Hit, rule

DOCKER = Platform.DOCKERFILE


def _select(resource: Resource, *ops: str) -> list[tuple[str, int]]:
    return [(str(i["args"]), int(i["line"])) for i in resource.body if i["op"] in ops]


@rule(
    "DKR001",
    "Image runs as root",
    Severity.HIGH,
    DOCKER,
    ["Dockerfile"],
    "The process runs as the root user, which is more privilege than an application needs and "
    "makes a container escape far more damaging.",
)
def root_user(resource: Resource, context: Context) -> Iterator[Hit]:
    """USER resets at each FROM, so only the final stage counts."""
    user = None
    for instruction in resource.body:
        if instruction["op"] == "FROM":
            user = None
        elif instruction["op"] == "USER":
            user = (str(instruction["args"]).split(":")[0], int(instruction["line"]))
    if user is None:
        yield Hit("the final stage has no USER instruction")
    elif user[0] in ("root", "0"):
        yield Hit(f"USER is {user[0]}", line=user[1])
