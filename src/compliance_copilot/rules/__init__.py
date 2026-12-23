"""Deterministic checks. Importing this package registers every rule."""

from . import terraform as _terraform  # noqa: F401
from .base import RULES, Context, Hit, Rule, rule

__all__ = ["RULES", "Context", "Hit", "Rule", "rule"]
