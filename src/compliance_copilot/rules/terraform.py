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
SSE_CONFIG = "aws_s3_bucket_server_side_encryption_configuration"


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
    sources = [resource, *companions(resource, context, SSE_CONFIG)]
    text = str([c for s in sources for c in blocks(s.body, "server_side_encryption_configuration")])
    text += str([r for s in sources if s.type == SSE_CONFIG for r in blocks(s.body, "rule")])
    if "aws:kms" not in text and "'sse_algorithm': '${" not in text:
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


ANYWHERE = {"0.0.0.0/0", "::/0"}
SENSITIVE_PORTS = {22: "SSH", 3389: "RDP", 3306: "MySQL", 5432: "PostgreSQL", 6379: "Redis"}


def _open_ports(body: dict[str, Any]) -> list[str]:
    sources = as_list(body.get("cidr_blocks")) + as_list(body.get("ipv6_cidr_blocks"))
    sources += [body.get("cidr_ipv4"), body.get("cidr_ipv6")]
    if not ANYWHERE.intersection(s for s in sources if isinstance(s, str)):
        return []
    if str(body.get("protocol", body.get("ip_protocol"))) == "-1":
        return ["all ports"]
    try:
        low, high = int(body.get("from_port", 0)), int(body.get("to_port", 0))
    except (TypeError, ValueError):
        return []
    return [f"{n} ({p})" for p, n in SENSITIVE_PORTS.items() if low <= p <= high]


@rule(
    "TF005",
    "Security group opens an administrative port to the internet",
    Severity.CRITICAL,
    TF,
    ["aws_security_group", "aws_security_group_rule", "aws_vpc_security_group_ingress_rule"],
    "Any address on the internet can reach a management or database port, so the network "
    "boundary does not limit inbound communications traffic.",
)
def open_ingress(resource: Resource, context: Context) -> Iterator[Hit]:
    if resource.type == "aws_security_group":
        rules = blocks(resource.body, "ingress")
    elif resource.type == "aws_security_group_rule" and resource.body.get("type") != "ingress":
        rules = []
    else:
        rules = [resource.body]
    if ports := sorted({p for r in rules for p in _open_ports(r)}):
        yield Hit(f"open to 0.0.0.0/0 or ::/0: {', '.join(ports)}")


@rule(
    "TF006",
    "Database storage is not encrypted",
    Severity.HIGH,
    TF,
    ["aws_db_instance", "aws_rds_cluster"],
    "Database files, snapshots and replicas are stored in plaintext, so information at rest is "
    "readable by anyone who obtains the underlying storage.",
)
def database_encryption(resource: Resource, context: Context) -> Iterator[Hit]:
    if off(resource.body.get("storage_encrypted")):
        yield Hit("storage_encrypted is not true")


@rule(
    "TF007",
    "Database is publicly accessible",
    Severity.CRITICAL,
    TF,
    ["aws_db_instance", "aws_rds_cluster_instance"],
    "The database gets a public address, placing it outside the managed network boundary.",
)
def database_public(resource: Resource, context: Context) -> Iterator[Hit]:
    if on(resource.body.get("publicly_accessible")):
        yield Hit("publicly_accessible = true")


@rule(
    "TF008",
    "Database backups are kept for less than 7 days",
    Severity.MEDIUM,
    TF,
    ["aws_db_instance", "aws_rds_cluster"],
    "Short or missing backups mean user-level and system-level data may not be recoverable "
    "after corruption or loss.",
)
def database_backups(resource: Resource, context: Context) -> Iterator[Hit]:
    days = resource.body.get("backup_retention_period", 0)
    if not is_unknown(days) and int(days) < 7:
        yield Hit(f"backup_retention_period is {days}")


CONDITION = re.compile(r'"?Condition"?\s*[=:]\s*\{(?:[^{}]|\{[^{}]*\})*\}')
STATEMENT = re.compile(r"\{[^{}]*\}")


def _wildcard(text: str, field: str) -> bool:
    return bool(re.search(rf'"?\b{field}"?\s*[=:]\s*\[?\s*\\?"\*\\?"', text))


@rule(
    "TF009",
    "IAM policy allows every action on every resource",
    Severity.CRITICAL,
    TF,
    [
        "aws_iam_policy",
        "aws_iam_role_policy",
        "aws_iam_user_policy",
        "aws_iam_group_policy",
        "data.aws_iam_policy_document",
    ],
    "The identity holds full administrative privileges, far beyond the access needed for its "
    "assigned tasks.",
)
def iam_wildcard(resource: Resource, context: Context) -> Iterator[Hit]:
    if resource.type.startswith("data."):
        admin = any(
            s.get("effect", "Allow") == "Allow"
            and "*" in as_list(s.get("actions"))
            and "*" in as_list(s.get("resources"))
            for s in blocks(resource.body, "statement")
        )
    else:
        text = CONDITION.sub("", str(resource.body.get("policy", "")))
        admin = any(
            "Allow" in s and _wildcard(s, "Action") and _wildcard(s, "Resource")
            for s in STATEMENT.findall(text)
        )
    if admin:
        yield Hit('Allow statement with Action "*" and Resource "*"')


@rule(
    "TF010",
    "CloudTrail log file validation is off",
    Severity.MEDIUM,
    TF,
    ["aws_cloudtrail"],
    "Audit records can be modified or deleted without detection, so audit information is not "
    "protected from tampering.",
)
def cloudtrail_validation(resource: Resource, context: Context) -> Iterator[Hit]:
    if off(resource.body.get("enable_log_file_validation")):
        yield Hit("enable_log_file_validation is not true")


@rule(
    "TF011",
    "KMS key rotation is off",
    Severity.MEDIUM,
    TF,
    ["aws_kms_key"],
    "The same cryptographic key material is used indefinitely, so a key that leaks once stays "
    "useful to an attacker. Key management should include rotation.",
)
def kms_rotation(resource: Resource, context: Context) -> Iterator[Hit]:
    symmetric = resource.body.get("customer_master_key_spec", "SYMMETRIC_DEFAULT")
    if symmetric == "SYMMETRIC_DEFAULT" and off(resource.body.get("enable_key_rotation")):
        yield Hit("enable_key_rotation is not true")


@rule(
    "TF012",
    "EKS API endpoint is open to the internet",
    Severity.HIGH,
    TF,
    ["aws_eks_cluster"],
    "The Kubernetes control plane accepts remote connections from any address instead of a "
    "limited set of managed networks.",
)
def eks_endpoint(resource: Resource, context: Context) -> Iterator[Hit]:
    for config in blocks(resource.body, "vpc_config"):
        public = config.get("endpoint_public_access", True)  # AWS defaults to public
        sources = config.get("public_access_cidrs", ["0.0.0.0/0"])
        if on(public) and "0.0.0.0/0" in as_list(sources):
            yield Hit("public endpoint allows 0.0.0.0/0")


@rule(
    "TF013",
    "EKS audit logging is off",
    Severity.HIGH,
    TF,
    ["aws_eks_cluster"],
    "The cluster does not generate audit records of API activity, so events cannot be logged, "
    "reviewed or investigated.",
)
def eks_logging(resource: Resource, context: Context) -> Iterator[Hit]:
    enabled = resource.body.get("enabled_cluster_log_types")
    if is_unknown(enabled):
        return
    if missing := {"api", "audit", "authenticator"} - set(as_list(enabled)):
        yield Hit(f"enabled_cluster_log_types is missing {', '.join(sorted(missing))}")


@rule(
    "TF014",
    "EC2 instance accepts IMDSv1",
    Severity.HIGH,
    TF,
    ["aws_instance", "aws_launch_template"],
    "The instance metadata service answers unauthenticated requests, so a request-forgery bug "
    "in an application can steal the credentials of the instance role.",
)
def imdsv1(resource: Resource, context: Context) -> Iterator[Hit]:
    options = blocks(resource.body, "metadata_options")
    if any(o.get("http_endpoint") == "disabled" for o in options):
        return
    if not any(
        o.get("http_tokens") == "required" or is_unknown(o.get("http_tokens")) for o in options
    ):
        yield Hit('metadata_options does not set http_tokens = "required"')


@rule(
    "TF015",
    "Log group keeps logs for less than a year or forever",
    Severity.LOW,
    TF,
    ["aws_cloudwatch_log_group"],
    "Audit record retention is not set to a defined period that supports after-the-fact "
    "investigation of incidents.",
)
def log_retention(resource: Resource, context: Context) -> Iterator[Hit]:
    days = resource.body.get("retention_in_days")
    if days is None:
        yield Hit("retention_in_days is not set")
    elif not is_unknown(days) and int(days) < 365:
        yield Hit(f"retention_in_days is {days}")


@rule(
    "TF016",
    "Load balancer serves plain HTTP",
    Severity.HIGH,
    TF,
    ["aws_lb_listener", "aws_alb_listener"],
    "Traffic is transmitted without cryptographic protection, so its confidentiality and "
    "integrity can be broken in transit.",
)
def http_listener(resource: Resource, context: Context) -> Iterator[Hit]:
    redirects = any(a.get("type") == "redirect" for a in blocks(resource.body, "default_action"))
    if resource.body.get("protocol") == "HTTP" and not redirects:
        yield Hit("HTTP listener does not redirect to HTTPS")


@rule(
    "TF017",
    "Container registry does not scan images on push",
    Severity.MEDIUM,
    TF,
    ["aws_ecr_repository"],
    "Images enter the registry without vulnerability scanning, so known flaws reach production "
    "unnoticed.",
)
def ecr_scanning(resource: Resource, context: Context) -> Iterator[Hit]:
    config = blocks(resource.body, "image_scanning_configuration")
    if all(off(c.get("scan_on_push")) for c in config):
        yield Hit("scan_on_push is not true")


@rule(
    "TF018",
    "Password is hardcoded",
    Severity.CRITICAL,
    TF,
    ["aws_db_instance", "aws_rds_cluster", "aws_redshift_cluster", "aws_docdb_cluster"],
    "An unencrypted static authenticator is stored in source code, where everyone with "
    "repository access, and every old commit, can reveal it.",
)
def hardcoded_password(resource: Resource, context: Context) -> Iterator[Hit]:
    for key in ("password", "master_password"):
        value = resource.body.get(key)
        if isinstance(value, str) and value and not is_unknown(value):
            yield Hit(f"{key} is a literal value")  # never copy the value into the report
