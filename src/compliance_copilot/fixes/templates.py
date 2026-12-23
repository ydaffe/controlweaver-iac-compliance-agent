"""Fixes with one well-known answer.

Rules without a template need a decision, such as which key or which image version to use.
Those go to the model if one is configured, and otherwise to a person.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from . import docker_edit as docker
from . import hcl_edit as hcl
from . import yaml_edit as yaml

Edit = Callable[[str, str], str | None]


@dataclass(frozen=True)
class Template:
    edit: Edit
    caution: str = ""  # what the reviewer must know before merging


TEMPLATES: dict[str, Template] = {}


def _attribute(key: str, value: str) -> Edit:
    return lambda text, address: hcl.set_attribute(text, address, key, value)


def _block(name: str, body: str) -> Edit:
    return lambda text, address: hcl.add_block(text, address, name, body)


def _companion(template: str) -> Edit:
    def edit(text: str, address: str) -> str | None:
        name = address.partition(".")[2]
        if hcl.block_span(text, address) is None:
            return None
        return hcl.append(text, template.replace("NAME", name))

    return edit


PUBLIC_ACCESS_BLOCK = """
resource "aws_s3_bucket_public_access_block" "NAME" {
  bucket                  = aws_s3_bucket.NAME.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
"""
VERSIONING = """
resource "aws_s3_bucket_versioning" "NAME" {
  bucket = aws_s3_bucket.NAME.id
  versioning_configuration {
    status = "Enabled"
  }
}
"""

TEMPLATES |= {
    "TF001": Template(
        _companion(PUBLIC_ACCESS_BLOCK),
        "Breaks any site or integration that reads this bucket anonymously.",
    ),
    "TF004": Template(_companion(VERSIONING), "Old versions add storage cost."),
    "TF006": Template(
        _attribute("storage_encrypted", "true"),
        "Terraform will destroy and recreate an existing database. Migrate through an "
        "encrypted snapshot copy first.",
    ),
    "TF007": Template(
        _attribute("publicly_accessible", "false"),
        "Clients outside the VPC lose their connection.",
    ),
    "TF008": Template(_attribute("backup_retention_period", "7")),
    "TF010": Template(_attribute("enable_log_file_validation", "true")),
    "TF011": Template(_attribute("enable_key_rotation", "true")),
    "TF013": Template(
        _attribute("enabled_cluster_log_types", '["api", "audit", "authenticator"]'),
        "CloudWatch charges for the added logs.",
    ),
    "TF014": Template(
        _block("metadata_options", 'http_tokens = "required"'),
        "Software that uses an old AWS SDK may lose access to its credentials.",
    ),
    "TF015": Template(_attribute("retention_in_days", "365")),
    "TF017": Template(_block("image_scanning_configuration", "scan_on_push = true")),
}


def _container(path: str, value: yaml.Value) -> Edit:
    keys = ["securityContext", *path.split(".")]
    return lambda text, address: yaml.set_in_container(text, address, keys, value)


TEMPLATES |= {
    "K8S001": Template(
        _container("privileged", False), "Agents that manage the node may stop working."
    ),
    "K8S002": Template(
        _container("runAsNonRoot", True),
        "The container will not start if its image is built to run as root.",
    ),
    "K8S003": Template(_container("allowPrivilegeEscalation", False)),
    "K8S004": Template(
        _container("capabilities.drop", '["ALL"]'),
        "Add back what the application needs, such as NET_BIND_SERVICE for ports below 1024.",
    ),
    "K8S005": Template(
        _container("readOnlyRootFilesystem", True),
        "Mount an emptyDir wherever the application writes, such as /tmp.",
    ),
    "K8S011": Template(
        lambda text, address: yaml.set_in_pod(
            text, address, ["automountServiceAccountToken"], False
        ),
        "Workloads that call the Kubernetes API need the token.",
    ),
    "K8S012": Template(_container("seccompProfile.type", "RuntimeDefault")),
}

TEMPLATES |= {
    "DKR001": Template(
        docker.add_user,
        "The application must not write to root-owned paths or bind to ports below 1024.",
    ),
}
