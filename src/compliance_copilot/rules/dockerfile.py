"""Dockerfile rules."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ..models import Platform, Resource, Severity
from .base import Context, Hit, rule
from .kubernetes import SECRET_NAME, mutable_tag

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


@rule(
    "DKR002",
    "Base image tag can change",
    Severity.MEDIUM,
    DOCKER,
    ["Dockerfile"],
    "Two builds of the same commit can contain different software, so the result no longer "
    "matches a known baseline configuration.",
)
def base_image_tag(resource: Resource, context: Context) -> Iterator[Hit]:
    stages = {"scratch"}
    for args, line in _select(resource, "FROM"):
        words = [w for w in args.split() if not w.startswith("--")]
        image = words[0]
        if image not in stages and "$" not in image and mutable_tag(image):
            yield Hit(f"FROM {image}", part=f"from/{image}", line=line)
        if len(words) == 3 and words[1].upper() == "AS":
            stages.add(words[2])


@rule(
    "DKR003",
    "Secret is written into the image",
    Severity.CRITICAL,
    DOCKER,
    ["Dockerfile"],
    "ENV and ARG values stay in the image history, so an unencrypted static authenticator is "
    "readable by anyone who can pull the image.",
)
def secret_in_image(resource: Resource, context: Context) -> Iterator[Hit]:
    for args, line in _select(resource, "ENV", "ARG"):
        pairs = [w.split("=", 1) for w in args.split() if "=" in w]
        if not pairs and len(args.split()) >= 2:
            pairs = [args.split(None, 1)]  # legacy `ENV KEY value`
        for name, value in pairs:
            if SECRET_NAME.search(name) and value.strip("\"'") and not value.startswith("$"):
                yield Hit(f"{name} has a literal value", part=f"env/{name}", line=line)


@rule(
    "DKR004",
    "Remote file is added without a checksum",
    Severity.MEDIUM,
    DOCKER,
    ["Dockerfile"],
    "The integrity of downloaded software is not verified, so a compromised server could "
    "deliver tampered components.",
)
def remote_add(resource: Resource, context: Context) -> Iterator[Hit]:
    for args, line in _select(resource, "ADD"):
        if re.search(r"https?://", args) and "--checksum=" not in args:
            yield Hit(
                "ADD from a URL without --checksum", part=f"line/{args.split()[0]}", line=line
            )


PIPE_TO_SHELL = re.compile(r"\b(curl|wget)\b[^|;&]*\|\s*(sudo\s+)?(ba|z|da)?sh\b")


@rule(
    "DKR005",
    "Downloaded script is piped to a shell",
    Severity.HIGH,
    DOCKER,
    ["Dockerfile"],
    "Code from the internet runs during the build without any integrity verification or "
    "signature check.",
)
def pipe_to_shell(resource: Resource, context: Context) -> Iterator[Hit]:
    for args, line in _select(resource, "RUN"):
        if PIPE_TO_SHELL.search(args):
            yield Hit("a download is piped straight to a shell", line=line)


@rule(
    "DKR006",
    "Image exposes SSH",
    Severity.MEDIUM,
    DOCKER,
    ["Dockerfile"],
    "A remote login service in a container is an unnecessary port and service that adds a way "
    "in without adding needed functionality.",
)
def exposes_ssh(resource: Resource, context: Context) -> Iterator[Hit]:
    for args, line in _select(resource, "EXPOSE"):
        if "22" in [p.split("/")[0] for p in args.split()]:
            yield Hit("EXPOSE 22", line=line)
