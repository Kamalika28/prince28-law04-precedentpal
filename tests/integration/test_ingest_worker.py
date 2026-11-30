"""Integration tests for the Day 10 ingestion worker."""

import pytest

from precedentpal.db.models import IngestItem, IngestJob
from precedentpal.db.session import make_engine, make_sessionmaker
from precedentpal.workers.ingest import process_ingest_item


@pytest.mark.asyncio
async def test_completed_item_is_not_processed_again(database_url, monkeypatch):
    monkeypatch.setenv("APP_ENV", "ci")
    monkeypatch.setenv("DATABASE_URL", database_url)

    from precedentpal.config import get_settings

    get_settings.cache_clear()
    engine = make_engine(get_settings())
    sessions = make_sessionmaker(engine)

    try:
        async with sessions() as session:
            job = IngestJob(requested=1)
            job.items = [
                IngestItem(
                    record={"sha256": "ab" * 32},
                    status="done",
                    attempts=1,
                    pages=2,
                )
            ]
            session.add(job)
            await session.commit()
            item_id = job.items[0].id

        await process_ingest_item({"sessions": sessions}, item_id)

        async with sessions() as session:
            item = await session.get(IngestItem, item_id)
            assert item.status == "done"
            assert item.attempts == 1
            assert item.pages == 2
            await session.delete(await session.get(IngestJob, item.job_id))
            await session.commit()
    finally:
        await engine.dispose()
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_startup_recovers_only_unfinished_items(database_url, monkeypatch):
    from unittest.mock import AsyncMock

    from precedentpal.config import get_settings
    from precedentpal.workers.ingest import shutdown, startup

    monkeypatch.setenv("APP_ENV", "ci")
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()

    engine = make_engine(get_settings())
    sessions = make_sessionmaker(engine)
    redis = AsyncMock()
    ctx = {"redis": redis}
    job_id = None

    try:
        async with sessions() as session:
            job = IngestJob(requested=3)
            job.items = [
                IngestItem(record={"test": "queued"}, status="queued"),
                IngestItem(record={"test": "running"}, status="running"),
                IngestItem(record={"test": "done"}, status="done"),
            ]
            session.add(job)
            await session.commit()
            job_id = job.id
            item_ids = [item.id for item in job.items]

        await startup(ctx)

        async with sessions() as session:
            queued, running, done = [await session.get(IngestItem, item_id) for item_id in item_ids]
            assert queued.status == "queued"
            assert running.status == "queued"
            assert done.status == "done"

        for item_id in item_ids[:2]:
            redis.enqueue_job.assert_any_await(
                "process_ingest_item", item_id, _job_id=f"ingest:{item_id}"
            )

        assert all(call.args[1] != item_ids[2] for call in redis.enqueue_job.await_args_list)
    finally:
        if "engine" in ctx:
            await shutdown(ctx)
        if job_id is not None:
            async with sessions() as session:
                job = await session.get(IngestJob, job_id)
                if job is not None:
                    await session.delete(job)
                    await session.commit()
        await engine.dispose()
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_worker_retries_then_fails_at_max_attempts(database_url, monkeypatch):
    from arq import Retry

    from precedentpal.config import get_settings
    from precedentpal.workers import ingest as worker

    monkeypatch.setenv("APP_ENV", "ci")
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("INGEST_MAX_TRIES", "2")
    get_settings.cache_clear()

    def fail_parse(_path):
        raise OSError("Simulated temporary failure")

    monkeypatch.setattr(worker, "parse_file", fail_parse)
    engine = make_engine(get_settings())
    sessions = make_sessionmaker(engine)
    job_id = None

    try:
        async with sessions() as session:
            job = IngestJob(requested=1)
            job.items = [
                IngestItem(
                    record={"sha256": "cd" * 32, "path": "test.pdf"},
                    status="queued",
                )
            ]
            session.add(job)
            await session.commit()
            job_id = job.id
            item_id = job.items[0].id

        with pytest.raises(Retry):
            await process_ingest_item({"sessions": sessions}, item_id)

        async with sessions() as session:
            item = await session.get(IngestItem, item_id)
            assert item.status == "queued"
            assert item.attempts == 1

        await process_ingest_item({"sessions": sessions}, item_id)

        async with sessions() as session:
            item = await session.get(IngestItem, item_id)
            assert item.status == "failed"
            assert item.attempts == 2
            assert "Simulated temporary failure" in item.error
    finally:
        if job_id is not None:
            async with sessions() as session:
                job = await session.get(IngestJob, job_id)
                if job is not None:
                    await session.delete(job)
                    await session.commit()
        await engine.dispose()
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_worker_records_parse_failure(database_url, monkeypatch):
    from sqlalchemy import select

    from precedentpal.config import get_settings
    from precedentpal.db.models import ParseFailure
    from precedentpal.ingest.parse import ParseError
    from precedentpal.workers import ingest as worker

    monkeypatch.setenv("APP_ENV", "ci")
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()

    def fail_parse(_path):
        raise ParseError("no_text_layer", "Simulated scanned PDF")

    monkeypatch.setattr(worker, "parse_file", fail_parse)
    engine = make_engine(get_settings())
    sessions = make_sessionmaker(engine)
    job_id = None
    record = {
        "sha256": "ef" * 32,
        "path": "data/raw/test/scanned.pdf",
        "url": "https://example.org/scanned.pdf",
    }

    try:
        async with sessions() as session:
            job = IngestJob(requested=1)
            job.items = [IngestItem(record=record)]
            session.add(job)
            await session.commit()
            job_id = job.id
            item_id = job.items[0].id

        await process_ingest_item({"sessions": sessions}, item_id)

        async with sessions() as session:
            item = await session.get(IngestItem, item_id)
            assert item.status == "failed"
            assert item.attempts == 1
            assert "no_text_layer" in item.error

            failure = await session.scalar(
                select(ParseFailure).where(ParseFailure.path == record["path"])
            )
            assert failure is not None
            assert failure.reason == "no_text_layer"
    finally:
        async with sessions() as session:
            failure = await session.scalar(
                select(ParseFailure).where(ParseFailure.path == record["path"])
            )
            if failure is not None:
                await session.delete(failure)
            if job_id is not None:
                job = await session.get(IngestJob, job_id)
                if job is not None:
                    await session.delete(job)
            await session.commit()
        await engine.dispose()
        get_settings.cache_clear()
