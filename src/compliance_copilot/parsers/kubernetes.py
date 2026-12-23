"""Parse Kubernetes manifests, keeping the line each object starts on."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ruamel.yaml import YAML

from ..models import Platform, Resource


def _objects(document: Any) -> Iterator[Any]:
    if not isinstance(document, dict):
        return
    if document.get("kind") == "List" and isinstance(document.get("items"), list):
        for item in document["items"]:
            yield from _objects(item)
    elif "kind" in document and "apiVersion" in document:
        yield document


def parse(path: str, text: str) -> list[Resource]:
    """YAML that is not a Kubernetes object (compose files, CI config) yields nothing."""
    resources = []
    for document in YAML(typ="rt").load_all(text):
        for obj in _objects(document):
            metadata = obj.get("metadata") or {}
            resources.append(
                Resource(
                    platform=Platform.KUBERNETES,
                    type=str(obj["kind"]),
                    name=str(metadata.get("name", "unnamed")),
                    path=path,
                    line=obj.lc.line + 1,
                    body=obj,
                )
            )
    return resources
