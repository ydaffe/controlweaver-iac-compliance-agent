from compliance_copilot.parsers import kubernetes

TWO = """apiVersion: v1
kind: Service
metadata:
  name: web
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
"""


def test_reads_every_document_with_its_line():
    found = kubernetes.parse("app.yaml", TWO)
    assert [(r.address, r.line) for r in found] == [("Service.web", 1), ("Deployment.web", 6)]


def test_unpacks_lists():
    pod = "- apiVersion: v1\n  kind: Pod\n  metadata: {name: a}\n"
    text = f"apiVersion: v1\nkind: List\nitems:\n{pod}"
    assert [r.address for r in kubernetes.parse("l.yaml", text)] == ["Pod.a"]


def test_ignores_yaml_that_is_not_kubernetes():
    assert kubernetes.parse("ci.yaml", "on: push\njobs: {}\n") == []
