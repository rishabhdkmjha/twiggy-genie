import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings
from app.core.errors import DomainError
from app.core.logging import setup_logging

logger = logging.getLogger("twiggy")


def create_app(with_mcp: bool = True, with_simulator: bool = True) -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)

    mcp_server = None
    if with_mcp:
        from app.mcp.server import build_mcp
        mcp_server = build_mcp()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        import asyncio
        task = None
        if with_simulator:
            from app.services.simulator_task import run_simulator
            task = asyncio.create_task(run_simulator())
        if mcp_server is not None:
            async with mcp_server.session_manager.run():
                yield
        else:
            yield
        if task:
            task.cancel()

    app = FastAPI(title="Twiggy Genie API", version="1.0.0", lifespan=lifespan,
                  description="Commerce API + MCP server (/mcp) + Genie agent for the India AI Open Round 2.")
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["*"])

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError):
        logger.info("domain_error", extra={"ctx": {"code": exc.code}})
        return JSONResponse(exc.to_dict(), status_code=exc.status_code)

    @app.api_route("/health", methods=["GET", "HEAD"], tags=["meta"])
    def health():
        """Liveness only: no DB access, no secrets. Safe for uptime monitors (GET or HEAD)."""
        return {"status": "ok"}

    @app.api_route("/ready", methods=["GET", "HEAD"], tags=["meta"])
    def ready():
        from sqlalchemy import func, select
        from app.core.db import get_sessionmaker
        from app.models import Restaurant, Dish
        try:
            with get_sessionmaker()() as db:
                if (db.scalar(select(func.count()).select_from(Restaurant)) >= 120 and
                        db.scalar(select(func.count()).select_from(Dish)) >= 3000):
                    return {"status": "ready"}
        except Exception:
            logger.warning("Readiness check failed")
        return JSONResponse({"status": "unavailable"}, status_code=503)

    app.include_router(router)
    from app.api.chat import router as chat_router
    app.include_router(chat_router)
    if mcp_server is not None:
        from app.mcp.server import mount_mcp
        mount_mcp(app, mcp_server)
    return app


app = create_app()
