"""HTTP API."""

# No `from __future__ import annotations`: FastAPI must see the local `Caller` type.

import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from . import __version__
from .auth import TokenStore
from .policy import Denied, Principal
from .publish import PublishError
from .service import NotFound, RunView, Service, Settings


class StartRequest(BaseModel):
    path: str = "."


class DecisionRequest(BaseModel):
    approved: bool
    comment: str = ""


def inside(workspace: Path, path: str) -> Path:
    """Resolve symlinks and `..` first, then check that the result is still in the workspace."""
    target = (workspace / path).resolve()
    if not target.is_relative_to(workspace.resolve()):
        raise NotFound("no such path in the workspace")
    return target


def create_app(service: Service, tokens: TokenStore, workspace: Path) -> FastAPI:
    app = FastAPI(title="Compliance Copilot", version=__version__)
    bearer = HTTPBearer(auto_error=False)

    def caller(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> Principal:
        principal = tokens.authenticate(credentials.credentials) if credentials else None
        if principal is None:
            raise HTTPException(401, "missing or invalid token", {"WWW-Authenticate": "Bearer"})
        return principal

    Caller = Annotated[Principal, Depends(caller)]

    @app.exception_handler(Denied)
    def denied(_: Request, error: Denied) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 403)

    @app.exception_handler(NotFound)
    def not_found(_: Request, error: NotFound) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 404)

    @app.exception_handler(PublishError)
    def publish_failed(_: Request, error: PublishError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 502)

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/runs", status_code=201)
    def start(body: StartRequest, principal: Caller) -> RunView:
        return service.start(inside(workspace, body.path), principal)

    @app.get("/runs/{run_id}")
    def get(run_id: str, principal: Caller) -> RunView:
        return service.get(run_id)

    @app.post("/runs/{run_id}/decision")
    def decide(run_id: str, body: DecisionRequest, principal: Caller) -> RunView:
        return service.decide(run_id, principal, body.approved, body.comment)

    @app.post("/runs/{run_id}/retry")
    def retry(run_id: str, principal: Caller) -> RunView:
        return service.retry(run_id, principal)

    return app


def from_env() -> FastAPI:
    """Entry point for uvicorn: `uvicorn --factory compliance_copilot.api:from_env`."""
    return create_app(
        Service(Settings.from_env()),
        TokenStore.load(Path(os.environ["COPILOT_TOKENS_FILE"])),
        Path(os.environ["COPILOT_WORKSPACE"]),
    )
