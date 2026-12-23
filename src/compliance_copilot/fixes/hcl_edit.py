"""Small text edits to Terraform that keep comments and formatting."""

from __future__ import annotations

import re


def _depth_change(line: str) -> int:
    """Braces opened minus closed, ignoring strings and comments."""
    bare = re.sub(r'"(?:[^"\\]|\\.)*"|#.*|//.*', "", line)
    return bare.count("{") - bare.count("}")


def block_span(text: str, address: str) -> tuple[int, int] | None:
    """Line indexes of a resource's opening line and closing brace."""
    type_, _, name = address.partition(".")
    header = re.compile(rf'^\s*resource\s+"{re.escape(type_)}"\s+"{re.escape(name)}"\s*\{{\s*$')
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if header.match(line):
            depth = 0
            for index in range(start, len(lines)):
                depth += _depth_change(lines[index])
                if depth == 0:
                    return start, index
    return None


def set_attribute(text: str, address: str, key: str, value: str) -> str | None:
    """Set a top-level attribute. Refuses to overwrite an expression such as var.x."""
    if (span := block_span(text, address)) is None:
        return None
    lines = text.splitlines()
    depth = 0
    for index in range(span[0], span[1]):
        if depth == 1 and (m := re.match(rf"^(\s*{key}\s*=\s*)(.+?)(\s*#.*)?$", lines[index])):
            if not re.fullmatch(r'true|false|\d+|"[^"$]*"|\[[^\[\]]*\]', m[2]):
                return None
            lines[index] = f"{m[1]}{value}{m[3] or ''}"
            return "\n".join(lines) + "\n"
        depth += _depth_change(lines[index])
    lines.insert(span[1], f"  {key} = {value}")
    return "\n".join(lines) + "\n"


def add_block(text: str, address: str, name: str, body: str) -> str | None:
    """Add a nested block, unless the resource already has one."""
    if (span := block_span(text, address)) is None:
        return None
    lines = text.splitlines()
    if any(re.match(rf"^\s*{name}\s*\{{", line) for line in lines[span[0] : span[1]]):
        return None
    lines[span[1] : span[1]] = ["", f"  {name} {{", f"    {body}", "  }"]
    return "\n".join(lines) + "\n"


def append(text: str, block: str) -> str:
    return text.rstrip("\n") + "\n\n" + block.strip("\n") + "\n"
