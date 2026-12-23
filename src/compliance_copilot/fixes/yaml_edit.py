"""Small text edits to Kubernetes YAML that keep comments and formatting."""

from __future__ import annotations

from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from ..rules.kubernetes import containers, pod_spec

Value = bool | str


def _render(value: Value) -> str:
    return str(value).lower() if isinstance(value, bool) else value


def _insert_line(lines: list[str], node: CommentedMap) -> int | None:
    """Where a new first-level key of `node` can go."""
    keys = list(node)
    first_line: int
    first_line, column = node.lc.key(keys[0])
    if not lines[first_line][:column].strip():
        return first_line
    if len(keys) > 1:  # the first key shares its line with a list dash
        return int(node.lc.key(keys[1])[0])
    return None if isinstance(node[keys[0]], dict | list) else first_line + 1


def set_path(text: str, node: Any, path: list[str], value: Value) -> str | None:
    """Set node[path...] = value. Returns None when the layout is too unusual to edit safely."""
    lines = text.splitlines()
    while True:
        if not isinstance(node, CommentedMap) or node.fa.flow_style() or not node:
            return None
        if path[0] not in node:
            break
        if len(path) == 1:
            line, column = node.lc.value(path[0])
            old = lines[line][column:]
            if isinstance(node[path[0]], dict | list):
                return None
            comment = old[old.index(" #") :] if " #" in old else ""
            lines[line] = lines[line][:column] + _render(value) + comment
            return "\n".join(lines) + "\n"
        node, path = node[path[0]], path[1:]

    at = _insert_line(lines, node)
    if at is None:
        return None
    indent = " " * node.lc.key(next(iter(node)))[1]
    new = [f"{indent}{'  ' * i}{key}:" for i, key in enumerate(path)]
    new[-1] += f" {_render(value)}"
    lines[at:at] = new
    return "\n".join(lines) + "\n"


def find_object(text: str, address: str) -> tuple[Any, str]:
    """The object at an address such as `Deployment.web/container/app`, and its part."""
    target, _, part = address.partition("/")
    kind, _, name = target.partition(".")
    for document in YAML(typ="rt").load_all(text):
        if (
            isinstance(document, dict)
            and document.get("kind") == kind
            and (document.get("metadata") or {}).get("name") == name
        ):
            return document, part
    return None, part


def set_in_container(text: str, address: str, path: list[str], value: Value) -> str | None:
    document, part = find_object(text, address)
    if document is None or not part.startswith("container/"):
        return None
    name = part.split("/")[1]
    matches = [c for c in containers(document) if c.get("name") == name]
    return set_path(text, matches[0], path, value) if len(matches) == 1 else None


def set_in_pod(text: str, address: str, path: list[str], value: Value) -> str | None:
    document, _ = find_object(text, address)
    return None if document is None else set_path(text, pod_spec(document), path, value)
