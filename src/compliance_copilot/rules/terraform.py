"""Terraform rules for AWS.

A value that is only known at plan time is never reported: a wrong finding costs more trust
than a missed one, and `terraform plan` output can be checked separately.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import PurePosixPath
from typing import Any

from ..models import Platform, Resource, Severity
from ..parsers.variables import is_unknown
from .base import Context, Hit, rule

TF = Platform.TERRAFORM


def on(value: Any) -> bool:
    return value is True or value == "true"


def off(value: Any) -> bool:
    """Missing or false, but not unknown."""
    return not on(value) and not is_unknown(value)


def blocks(body: dict[str, Any], name: str) -> list[dict[str, Any]]:
    value = body.get(name) or []
    return [b for b in (value if isinstance(value, list) else [value]) if isinstance(b, dict)]


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def companions(resource: Resource, context: Context, type_: str) -> list[Resource]:
    """Resources in the same directory that configure this bucket."""
    here = PurePosixPath(resource.path).parent
    literal = resource.body.get("bucket")
    return [
        other
        for other in context.of_type(type_)
        if PurePosixPath(other.path).parent == here
        and (
            f"{resource.address}." in str(other.body.get("bucket"))
            or (literal and other.body.get("bucket") == literal)
        )
    ]


@rule(
    "TF001",
    "S3 bucket has no public access block",
    Severity.HIGH,
    TF,
    ["aws_s3_bucket"],
    "Without a public access block, one mistaken ACL or bucket policy exposes stored objects "
    "to anyone on the internet.",
)
def public_access_block(resource: Resource, context: Context) -> Iterator[Hit]:
    flags = (
        "block_public_acls",
        "block_public_policy",
        "ignore_public_acls",
        "restrict_public_buckets",
    )
    found = companions(resource, context, "aws_s3_bucket_public_access_block")
    if not found:
        yield Hit("no aws_s3_bucket_public_access_block refers to this bucket")
    for other in found:
        if missing := [f for f in flags if off(other.body.get(f))]:
            yield Hit(f"public access block does not set {', '.join(missing)}")


@rule(
    "TF002",
    "S3 ACL grants public access",
    Severity.CRITICAL,
    TF,
    ["aws_s3_bucket", "aws_s3_bucket_acl"],
    "A public ACL lets unauthenticated users read or write every object in the bucket.",
)
def public_acl(resource: Resource, context: Context) -> Iterator[Hit]:
    acl = resource.body.get("acl")
    if acl in ("public-read", "public-read-write", "authenticated-read"):
        yield Hit(f'acl = "{acl}"')


@rule(
    "TF003",
    "S3 bucket is not encrypted with a customer-managed key",
    Severity.MEDIUM,
    TF,
    ["aws_s3_bucket"],
    "Stored data relies on the provider default key, so the organization cannot control, "
    "rotate or revoke the key that protects information at rest.",
)
def bucket_encryption(resource: Resource, context: Context) -> Iterator[Hit]:
    configs = [resource.body] if "server_side_encryption_configuration" in resource.body else []
    text = str([c.get("server_side_encryption_configuration") for c in configs])
    for other in companions(
        resource, context, "aws_s3_bucket_server_side_encryption_configuration"
    ):
        text += str(other.body)
    if "aws:kms" not in text and "${" not in text:
        yield Hit("no server-side encryption configuration uses aws:kms")


@rule(
    "TF004",
    "S3 bucket versioning is off",
    Severity.LOW,
    TF,
    ["aws_s3_bucket"],
    "Overwritten or deleted objects cannot be recovered, so there is no backup to restore from.",
)
def bucket_versioning(resource: Resource, context: Context) -> Iterator[Hit]:
    inline = [b.get("enabled") for b in blocks(resource.body, "versioning")]
    separate = [
        b.get("status")
        for other in companions(resource, context, "aws_s3_bucket_versioning")
        for b in blocks(other.body, "versioning_configuration")
    ]
    if not any(on(v) or v == "Enabled" or is_unknown(v) for v in inline + separate):
        yield Hit("versioning is not enabled")
