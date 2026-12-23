"""Kubernetes rules."""

from __future__ import annotations

import re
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


@rule(
    "K8S002",
    "Container may run as root",
    Severity.HIGH,
    K8S,
    WORKLOADS,
    "The process can run as the root user, which is more privilege than an application needs "
    "and makes a container escape far more damaging.",
)
def run_as_root(resource: Resource, context: Context) -> Iterator[Hit]:
    pod_level = pod_spec(resource.body).get("securityContext") or {}
    for c in containers(resource.body):
        effective = {**pod_level, **security(c)}
        user = effective.get("runAsUser")
        if user == 0:
            yield at(c, "runAsUser is 0")
        elif effective.get("runAsNonRoot") is not True and not user:
            yield at(c, "runAsNonRoot is not true")


@rule(
    "K8S003",
    "Container allows privilege escalation",
    Severity.HIGH,
    K8S,
    WORKLOADS,
    "A process can gain more privileges than its parent, for example through a setuid binary, "
    "which defeats least privilege.",
)
def privilege_escalation(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        if security(c).get("allowPrivilegeEscalation") is not False:
            yield at(c, "allowPrivilegeEscalation is not false")


@rule(
    "K8S004",
    "Container keeps default Linux capabilities",
    Severity.MEDIUM,
    K8S,
    WORKLOADS,
    "The container keeps kernel functions it does not use. Only essential capabilities should "
    "be provided and everything else restricted.",
)
def capabilities(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        dropped = (security(c).get("capabilities") or {}).get("drop") or []
        if "ALL" not in [str(d).upper() for d in dropped]:
            yield at(c, "capabilities.drop does not include ALL")


@rule(
    "K8S005",
    "Container file system is writable",
    Severity.MEDIUM,
    K8S,
    WORKLOADS,
    "An attacker can change software inside the running container, and unauthorized changes to "
    "that software would not be prevented.",
)
def writable_root(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        if security(c).get("readOnlyRootFilesystem") is not True:
            yield at(c, "readOnlyRootFilesystem is not true")


@rule(
    "K8S006",
    "Pod shares the node's namespaces",
    Severity.HIGH,
    K8S,
    WORKLOADS,
    "The pod shares network, process or IPC space with the node, so it is not isolated in its "
    "own execution domain.",
)
def host_namespaces(resource: Resource, context: Context) -> Iterator[Hit]:
    spec = pod_spec(resource.body)
    if shared := [k for k in ("hostNetwork", "hostPID", "hostIPC") if spec.get(k) is True]:
        yield Hit(f"{', '.join(shared)} set to true")


@rule(
    "K8S007",
    "Pod mounts a path from the node",
    Severity.HIGH,
    K8S,
    WORKLOADS,
    "A hostPath volume gives the pod access to files that belong to the node and to other "
    "workloads, bypassing the separation between processes.",
)
def host_path(resource: Resource, context: Context) -> Iterator[Hit]:
    for volume in pod_spec(resource.body).get("volumes") or []:
        if isinstance(volume, dict) and "hostPath" in volume:
            path = (volume["hostPath"] or {}).get("path", "?")
            yield Hit(f"hostPath {path}", part=f"volume/{volume.get('name', 'unnamed')}")


@rule(
    "K8S008",
    "Container has no resource limits",
    Severity.MEDIUM,
    K8S,
    WORKLOADS,
    "One container can use all memory on a node and cause a denial of service for every other "
    "workload. Resource availability is not protected.",
)
def resource_limits(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        if "memory" not in ((c.get("resources") or {}).get("limits") or {}):
            yield at(c, "resources.limits.memory is not set")


def mutable_tag(image: str) -> bool:
    """True when the same reference can point at different images over time."""
    if "@sha256:" in image:
        return False
    tag = image.rsplit("/", 1)[-1].partition(":")[2]
    return tag in ("", "latest")


@rule(
    "K8S009",
    "Image tag can change",
    Severity.MEDIUM,
    K8S,
    WORKLOADS,
    "The same manifest can run different software from one day to the next, so the running "
    "system no longer matches its baseline configuration.",
)
def image_tag(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        image = str(c.get("image", ""))
        if image and mutable_tag(image):
            yield at(c, f"image is {image}")


SECRET_NAME = re.compile(
    r"(PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY)$", re.IGNORECASE
)


@rule(
    "K8S010",
    "Secret is written into the manifest",
    Severity.CRITICAL,
    K8S,
    WORKLOADS,
    "An unencrypted static authenticator is stored in the manifest, where everyone with read "
    "access to the repository or the cluster can see it.",
)
def literal_secret(resource: Resource, context: Context) -> Iterator[Hit]:
    for c in containers(resource.body):
        for env in c.get("env") or []:
            if isinstance(env, dict) and env.get("value") and SECRET_NAME.search(str(env["name"])):
                yield Hit(
                    f"env {env['name']} has a literal value",
                    part=f"container/{c.get('name', 'unnamed')}/env/{env['name']}",
                    line=env.lc.line + 1 if hasattr(env, "lc") else None,
                )


@rule(
    "K8S011",
    "Service account token is mounted automatically",
    Severity.LOW,
    K8S,
    WORKLOADS,
    "Every container receives a credential for the Kubernetes API even when the application "
    "never uses it, which is more access than its task requires.",
)
def service_account_token(resource: Resource, context: Context) -> Iterator[Hit]:
    if pod_spec(resource.body).get("automountServiceAccountToken") is not False:
        yield Hit("automountServiceAccountToken is not false")


@rule(
    "K8S012",
    "Container has no seccomp profile",
    Severity.LOW,
    K8S,
    WORKLOADS,
    "The process can call every kernel system call. Restricting unneeded functions reduces "
    "what an attacker can do from inside the container.",
)
def seccomp(resource: Resource, context: Context) -> Iterator[Hit]:
    pod_level = (pod_spec(resource.body).get("securityContext") or {}).get("seccompProfile") or {}
    for c in containers(resource.body):
        profile = security(c).get("seccompProfile") or pod_level
        if profile.get("type") not in ("RuntimeDefault", "Localhost"):
            yield at(c, "seccompProfile is not RuntimeDefault or Localhost")


@rule(
    "K8S013",
    "RBAC role grants every permission",
    Severity.CRITICAL,
    K8S,
    ["Role", "ClusterRole"],
    "Any account bound to this role can perform every action on every resource, which is "
    "administrative privilege rather than the access needed for a task.",
)
def rbac_wildcard(resource: Resource, context: Context) -> Iterator[Hit]:
    for entry in resource.body.get("rules") or []:
        if "*" in (entry.get("verbs") or []) and "*" in (entry.get("resources") or []):
            yield Hit('rule with verbs "*" and resources "*"')
            return


@rule(
    "K8S014",
    "Account is bound to cluster-admin",
    Severity.CRITICAL,
    K8S,
    ["ClusterRoleBinding", "RoleBinding"],
    "The subject becomes a privileged account with full administrative control of the cluster.",
)
def cluster_admin(resource: Resource, context: Context) -> Iterator[Hit]:
    if (resource.body.get("roleRef") or {}).get("name") == "cluster-admin":
        subjects = [str(s.get("name")) for s in resource.body.get("subjects") or []]
        yield Hit(f"cluster-admin granted to {', '.join(subjects) or 'no subjects'}")


@rule(
    "K8S015",
    "Ingress has no TLS",
    Severity.HIGH,
    K8S,
    ["Ingress"],
    "Requests are transmitted without cryptographic protection, so their confidentiality and "
    "integrity can be broken in transit.",
)
def ingress_tls(resource: Resource, context: Context) -> Iterator[Hit]:
    if not (resource.body.get("spec") or {}).get("tls"):
        yield Hit("spec.tls is not set")


def _namespace(body: Any) -> str:
    return str((body.get("metadata") or {}).get("namespace", "default"))


@rule(
    "K8S016",
    "Namespace has no network policy",
    Severity.MEDIUM,
    K8S,
    WORKLOADS,
    "Every pod can talk to every other pod. Nothing enforces which information flows are "
    "allowed between workloads or controls communications at internal boundaries.",
)
def network_policy(resource: Resource, context: Context) -> Iterator[Hit]:
    """Reported once per namespace and file, on its first workload."""
    here = _namespace(resource.body)
    if any(_namespace(p.body) == here for p in context.of_type("NetworkPolicy")):
        return
    peers = [
        r
        for r in context.of_type(*WORKLOADS)
        if r.path == resource.path and _namespace(r.body) == here
    ]
    if peers and peers[0] is resource:
        yield Hit(f"no NetworkPolicy found for namespace {here}", part=f"namespace/{here}")
