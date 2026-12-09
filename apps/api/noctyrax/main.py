import json
import logging
import re
from asyncio import timeout
from contextlib import asynccontextmanager
from time import monotonic
from traceback import walk_tb
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware

from noctyrax.auth import AuthError, create_auth_router
from noctyrax.config import Settings
from noctyrax.db import AccessDenied, RuntimeIsolationError, assert_runtime, runtime_engine

log = logging.getLogger("uvicorn.error")


class Health(BaseModel):
    status: Literal["ok"]


class Problem(BaseModel):
    type: str
    title: str
    status: int
    code: str
    requestId: str


def problem(status: int, request_id: str, code: str, title: str):
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": title,
            "status": status,
            "code": code,
            "requestId": request_id,
        },
    )


def emit(event: str, **fields):
    log.info(json.dumps({"event": event, **fields}, separators=(",", ":")))


class RequestBoundary:
    def __init__(self, app, limit: int, trusted_hosts: list[str], test_diagnostics: bool = False):
        self.app = app
        self.limit = limit
        self.trusted_hosts = {host.lower() for host in trusted_hosts}
        self.test_diagnostics = test_diagnostics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        started = monotonic()
        status = 500
        started_response = False

        async def response(message):
            nonlocal status, started_response
            if message["type"] == "http.response.start":
                status = message["status"]
                started_response = True
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"cache-control", b"no-store"),
                ]
            await send(message)

        async def reject(code, key, title):
            await problem(code, request_id, key, title)(scope, receive, response)

        try:
            hosts = [value for name, value in scope["headers"] if name == b"host"]
            host = (
                re.fullmatch(rb"([a-zA-Z0-9.-]+)(?::[0-9]{1,5})?", hosts[0])
                if len(hosts) == 1
                else None
            )
            if host is None or host[1].decode().lower() not in self.trusted_hosts:
                await reject(400, "invalid_host", "Invalid host")
                return
            request_limit = self.limit

            if scope.get("method") == "PUT" and re.fullmatch(
                r"/api/v1/auth/organizations/"
                r"[0-9a-fA-F]{8}-"
                r"[0-9a-fA-F]{4}-"
                r"[0-9a-fA-F]{4}-"
                r"[0-9a-fA-F]{4}-"
                r"[0-9a-fA-F]{12}/branding",
                scope.get("path", ""),
            ):
                request_limit = min(self.limit, 360_000)

            if scope.get("method") == "POST" and re.fullmatch(
                r"/api/v1/auth/soc/[0-9a-fA-F-]{36}/evidence-file-add", scope.get("path", "")
            ):
                request_limit = min(self.limit, 360_000)

            lengths = [value for name, value in scope["headers"] if name == b"content-length"]
            if lengths and (len(lengths) != 1 or not lengths[0].isdigit()):
                await reject(400, "invalid_length", "Invalid request length")
                return
            if lengths and (len(lengths[0]) > 10 or int(lengths[0]) > request_limit):
                await reject(413, "request_too_large", "Request too large")
                return
            body = bytearray()
            while True:
                remaining = 10 - (monotonic() - started)
                try:
                    async with timeout(remaining):
                        message = await receive()
                except TimeoutError:
                    await reject(408, "request_timeout", "Request body timed out")
                    return
                if message["type"] == "http.disconnect":
                    status = 499
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > request_limit:
                    await reject(413, "request_too_large", "Request too large")
                    return
                body.extend(chunk)
                if not message.get("more_body"):
                    break

            delivered = False

            async def replay():
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            await self.app(scope, replay, response)
        except Exception as error:
            if started_response:
                raise
            emit("request_failed", request_id=request_id)
            if self.test_diagnostics:
                # Record code locations only. SQL errors and locals can embed secrets.
                locations = [
                    f"{frame.f_code.co_name}:{line}"
                    for frame, line in walk_tb(error.__traceback__)
                    if frame.f_globals.get("__name__", "").startswith("noctyrax.")
                ]
                origin = getattr(error, "orig", None)
                sqlstate = getattr(origin, "sqlstate", None)
                log.warning(
                    "test_request_failed id=%s error=%s sqlstate=%s frames=%s",
                    request_id,
                    type(error).__name__,
                    sqlstate
                    if isinstance(sqlstate, str) and re.fullmatch(r"[A-Z0-9]{5}", sqlstate)
                    else None,
                    locations,
                )
            await reject(500, "internal_error", "Internal server error")
        finally:
            emit(
                "http_request",
                request_id=request_id,
                status=status,
                duration_ms=round((monotonic() - started) * 1000, 2),
            )


def create_app(settings: Settings | None = None, *, test_diagnostics: bool = False) -> FastAPI:
    config = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine = runtime_engine(config.database_url.get_secret_value())
        try:
            with Redis.from_url(
                config.redis_url.get_secret_value(),
                socket_connect_timeout=2,
                socket_timeout=2,
            ) as redis:
                app.state.engine = engine
                app.state.redis = redis
                yield
        finally:
            engine.dispose()

    app = FastAPI(title="NocTyraX API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_methods=["GET"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(
        RequestBoundary,
        limit=config.max_request_bytes,
        trusted_hosts=config.trusted_hosts,
        test_diagnostics=test_diagnostics,
    )
    api = APIRouter(prefix="/api/v1")
    api.include_router(create_auth_router(config))

    @app.exception_handler(AuthError)
    async def auth_error(request: Request, error: AuthError):
        return problem(error.status, request.state.request_id, error.code, error.title)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, _error):
        return problem(422, request.state.request_id, "invalid_request", "Invalid request")

    @app.exception_handler(AccessDenied)
    async def denied(request: Request, _error):
        return problem(403, request.state.request_id, "access_denied", "Access denied")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error):
        return problem(
            error.status_code, request.state.request_id, "http_error", "Request rejected"
        )

    @api.get("/health/live", response_model=Health)
    def live():
        return Health(status="ok")

    @api.get(
        "/health/ready",
        response_model=Health,
        responses={
            503: {
                "description": "Unavailable",
                "content": {"application/problem+json": {"schema": Problem.model_json_schema()}},
            },
        },
    )
    def ready(request: Request):
        try:
            with Session(app.state.engine) as session:
                assert_runtime(session)
            dependencies_ready = app.state.redis.ping()
        except (RedisError, RuntimeIsolationError, SQLAlchemyError):
            dependencies_ready = False
        if dependencies_ready:
            return Health(status="ok")
        emit("readiness_failed", request_id=request.state.request_id)
        return problem(503, request.state.request_id, "not_ready", "Service unavailable")

    app.include_router(api)
    return app
