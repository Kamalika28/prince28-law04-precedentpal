"""App factory: build a fully wired FastAPI app from settings."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from arq.connections import RedisSettings
from arq.worker import Worker
from fastapi import APIRouter, FastAPI

from precedentpal.api.errors import register_error_handlers
from precedentpal.api.middleware import request_context
from precedentpal.api.routes import chat, documents, health, ingest
from precedentpal.config import Settings, get_settings
from precedentpal.db.llm_calls import make_recorder
from precedentpal.db.session import make_engine, make_sessionmaker
from precedentpal.llm.gateway import build_gateway
from precedentpal.logging_setup import setup_logging

logger = logging.getLogger("precedentpal")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)
    engine = make_engine(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("starting", extra={"status": settings.app_env})
        worker = None
        worker_task = None

        try:
            if settings.worker_in_api:
                from precedentpal.workers.ingest import (
                    process_ingest_item,
                    shutdown,
                    startup,
                )

                started = asyncio.Event()

                async def worker_startup(ctx: dict) -> None:
                    await startup(ctx)
                    started.set()

                worker = Worker(
                    functions=[process_ingest_item],
                    redis_settings=RedisSettings.from_dsn(settings.redis_url),
                    on_startup=worker_startup,
                    on_shutdown=shutdown,
                    handle_signals=False,
                    max_jobs=settings.ingest_concurrency,
                    job_timeout=settings.ingest_job_timeout,
                    max_tries=settings.ingest_max_tries,
                    ctx={"settings": settings},
                )

                worker_task = asyncio.create_task(worker.async_run())
                ready_task = asyncio.create_task(started.wait())

                done, _ = await asyncio.wait(
                    {worker_task, ready_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )

                ready_task.cancel()
                with suppress(asyncio.CancelledError):
                    await ready_task

                if worker_task in done:
                    await worker_task
                    raise RuntimeError("ARQ worker stopped before startup completed")

                logger.info("embedded ingestion worker started")

            yield

        finally:
            if worker is not None and worker_task is not None:
                try:
                    await worker.close()
                finally:
                    with suppress(asyncio.CancelledError):
                        await worker_task

            await engine.dispose()

    app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.system_prompt = chat.load_prompt(settings.prompts_dir)
    app.state.gateway = build_gateway(settings, make_recorder(app.state.sessionmaker))

    app.middleware("http")(request_context)
    register_error_handlers(app)

    v1 = APIRouter(prefix="/v1")
    v1.include_router(documents.router)
    v1.include_router(chat.router)
    v1.include_router(ingest.router)
    app.include_router(health.router)
    app.include_router(v1)
    return app
