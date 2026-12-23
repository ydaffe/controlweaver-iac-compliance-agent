from compliance_copilot.fixes.yaml_edit import set_in_container, set_in_pod

TEXT = """# web tier
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
        - name: app # main
          image: "app:1"
          securityContext:
            privileged: true # legacy
        - name: sidecar
          image: side:1
"""
WEB = "Deployment.web"


def test_replaces_a_value_and_keeps_its_comment():
    result = set_in_container(
        TEXT, f"{WEB}/container/app", ["securityContext", "privileged"], False
    )
    assert result == TEXT.replace("true # legacy", "false # legacy")


def test_adds_nested_keys_to_the_right_container():
    result = set_in_container(
        TEXT, f"{WEB}/container/sidecar", ["securityContext", "runAsNonRoot"], True
    )
    block = "          securityContext:\n            runAsNonRoot: true\n"
    assert result == TEXT.replace("          image: side:1", block + "          image: side:1")


def test_adds_a_pod_level_key():
    result = set_in_pod(TEXT, WEB, ["automountServiceAccountToken"], False)
    line = "      automountServiceAccountToken: false\n"
    assert result == TEXT.replace("      containers:", line + "      containers:")


def test_refuses_inline_maps():
    text = TEXT.replace(
        "securityContext:\n            privileged: true # legacy",
        "securityContext: {privileged: true}",
    )
    assert (
        set_in_container(text, f"{WEB}/container/app", ["securityContext", "privileged"], False)
        is None
    )
