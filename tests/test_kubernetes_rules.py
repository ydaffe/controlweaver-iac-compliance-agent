from textwrap import indent

from helpers import k8s, scan_text


def pod(container: str = "", spec: str = "") -> str:
    return (
        "apiVersion: v1\nkind: Pod\nmetadata:\n  name: web\nspec:\n"
        + indent(spec, "  ")
        + "  containers:\n  - name: app\n    image: example.com/app:1.2.3\n"
        + indent(container, "    ")
    )


def context(line: str) -> str:
    return f"securityContext:\n  {line}\n"


def test_k8s001_privileged():
    assert "K8S001" in k8s(pod(context("privileged: true")))
    assert "K8S001" not in k8s(pod())


def test_findings_point_at_the_container():
    finding = next(
        f for f in scan_text(pod(context("privileged: true")), "a.yaml") if f.rule_id == "K8S001"
    )
    assert (finding.address, finding.line) == ("Pod.web/container/app", 7)


def test_cronjob_containers_are_checked():
    text = """apiVersion: batch/v1
kind: CronJob
metadata: {name: nightly}
spec:
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - {name: a, image: "x:1", securityContext: {privileged: true}}
"""
    assert "K8S001" in k8s(text)


def test_k8s002_run_as_root():
    assert "K8S002" in k8s(pod())
    assert "K8S002" not in k8s(pod(context("runAsNonRoot: true")))
    assert "K8S002" not in k8s(pod(spec="securityContext:\n  runAsNonRoot: true\n"))
    assert "K8S002" in k8s(pod(context("runAsUser: 0")))


def test_k8s003_privilege_escalation():
    assert "K8S003" in k8s(pod())
    assert "K8S003" not in k8s(pod(context("allowPrivilegeEscalation: false")))


def test_k8s004_capabilities():
    assert "K8S004" in k8s(pod())
    assert "K8S004" in k8s(pod(context('capabilities: {drop: ["NET_RAW"]}')))
    assert "K8S004" not in k8s(pod(context('capabilities: {drop: ["ALL"]}')))


def test_k8s005_writable_root():
    assert "K8S005" in k8s(pod())
    assert "K8S005" not in k8s(pod(context("readOnlyRootFilesystem: true")))


def test_k8s006_host_namespaces():
    assert "K8S006" in k8s(pod(spec="hostPID: true\n"))
    assert "K8S006" not in k8s(pod(spec="hostPID: false\n"))


def test_k8s007_host_path():
    volume = "volumes:\n- name: sock\n  %s\n"
    assert "K8S007" in k8s(pod(spec=volume % "hostPath: {path: /var/run/docker.sock}"))
    assert "K8S007" not in k8s(pod(spec=volume % "emptyDir: {}"))


def test_k8s008_resource_limits():
    assert "K8S008" in k8s(pod())
    assert "K8S008" not in k8s(pod("resources:\n  limits: {memory: 256Mi}\n"))


def test_k8s009_image_tag():
    def with_image(image: str) -> set[str]:
        return k8s(pod().replace("example.com/app:1.2.3", image))

    assert "K8S009" in with_image("nginx")
    assert "K8S009" in with_image("localhost:5000/nginx")
    assert "K8S009" in with_image("nginx:latest")
    assert "K8S009" not in with_image("nginx:1.27.3")
    assert "K8S009" not in with_image("nginx@sha256:" + "a" * 64)


def test_k8s010_literal_secret():
    literal = "env:\n- name: DB_PASSWORD\n  value: s3cr3t-value\n"
    reference = (
        "env:\n- name: DB_PASSWORD\n  valueFrom:\n    secretKeyRef: {name: db, key: password}\n"
    )
    assert "K8S010" in k8s(pod(literal))
    assert "K8S010" not in k8s(pod(reference))
    assert "K8S010" not in k8s(pod("env:\n- name: LOG_LEVEL\n  value: debug\n"))
    assert "s3cr3t" not in "".join(f.model_dump_json() for f in scan_text(pod(literal), "a.yaml"))


def test_k8s011_service_account_token():
    assert "K8S011" in k8s(pod())
    assert "K8S011" not in k8s(pod(spec="automountServiceAccountToken: false\n"))


def test_k8s012_seccomp():
    assert "K8S012" in k8s(pod())
    assert "K8S012" not in k8s(pod(context("seccompProfile: {type: RuntimeDefault}")))
    assert "K8S012" in k8s(pod(context("seccompProfile: {type: Unconfined}")))


def test_k8s013_rbac_wildcard():
    role = """apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata: {name: r}
rules:
- apiGroups: ["*"]
  resources: ["%s"]
  verbs: ["%s"]
"""
    assert "K8S013" in k8s(role % ("*", "*"))
    assert "K8S013" not in k8s(role % ("pods", "get"))


def test_k8s014_cluster_admin():
    binding = """apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata: {name: b}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: ClusterRole, name: %s}
subjects:
- {kind: ServiceAccount, name: ci, namespace: default}
"""
    assert "K8S014" in k8s(binding % "cluster-admin")
    assert "K8S014" not in k8s(binding % "view")


def test_k8s015_ingress_tls():
    ingress = "apiVersion: networking.k8s.io/v1\nkind: Ingress\nmetadata: {name: i}\nspec:\n  %s\n"
    assert "K8S015" in k8s(ingress % "rules: []")
    assert "K8S015" not in k8s(ingress % "tls: [{hosts: [a.example], secretName: t}]")


def test_k8s016_network_policy():
    policy = """---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: deny, namespace: %s}
spec: {podSelector: {}}
"""
    assert "K8S016" in k8s(pod())
    assert "K8S016" in k8s(pod() + policy % "other")
    assert "K8S016" not in k8s(pod() + policy % "default")


def test_k8s016_reports_a_namespace_once():
    two = pod() + "---\n" + pod().replace("name: web", "name: api")
    assert [f.rule_id for f in scan_text(two, "a.yaml")].count("K8S016") == 1
