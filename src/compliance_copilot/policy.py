"""Who may do what."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class Role(StrEnum):
    VIEWER = "viewer"  # read runs
    OPERATOR = "operator"  # start runs
    APPROVER = "approver"  # start and approve runs


class Principal(BaseModel):
    subject: str
    role: Role


class Denied(Exception):
    pass


def require_start(principal: Principal) -> None:
    if principal.role is Role.VIEWER:
        raise Denied("viewers cannot start runs")


def require_approve(
    principal: Principal, requested_by: str, allow_self_approval: bool = False
) -> None:
    """Separation of duties (AC-5): the person who asked for a change does not approve it."""
    if principal.role is not Role.APPROVER:
        raise Denied("only approvers can decide on a run")
    if principal.subject == requested_by and not allow_self_approval:
        raise Denied("the person who started a run cannot approve it")
