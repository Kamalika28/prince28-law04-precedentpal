import asyncio

from fastapi.testclient import TestClient

from precedentpal.api import main as api_main
from precedentpal.workers import ingest as ingest_worker


def test_embedded_worker_starts_and_stops(settings, monkeypatch):
    settings.worker_in_api = True
    events = []

    async def fake_startup(ctx):
        assert ctx["settings"] is settings
        events.append("startup")

    async def fake_shutdown(ctx):
        events.append("shutdown")

    class FakeWorker:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.stop = asyncio.Event()

        async def async_run(self):
            await self.kwargs["on_startup"](self.kwargs["ctx"])
            events.append("running")
            await self.stop.wait()

        async def close(self):
            events.append("closing")
            self.stop.set()
            await self.kwargs["on_shutdown"](self.kwargs["ctx"])

    monkeypatch.setattr(api_main, "Worker", FakeWorker)
    monkeypatch.setattr(ingest_worker, "startup", fake_startup)
    monkeypatch.setattr(ingest_worker, "shutdown", fake_shutdown)

    app = api_main.create_app(settings)

    with TestClient(app):
        assert "startup" in events
        assert "running" in events
        assert "shutdown" not in events

    assert events == ["startup", "running", "closing", "shutdown"]


def test_embedded_worker_stays_disabled(settings, monkeypatch):
    settings.worker_in_api = False

    def unexpected_worker(**kwargs):
        raise AssertionError("Worker must not start when worker_in_api is False")

    monkeypatch.setattr(api_main, "Worker", unexpected_worker)

    app = api_main.create_app(settings)

    with TestClient(app):
        pass
