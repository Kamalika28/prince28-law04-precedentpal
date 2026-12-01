"""Create and inspect ingestion jobs."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from precedentpal.db.models import (
    Document,
    IngestItem,
    IngestJob,
    ParseFailure,
)
from precedentpal.ingest.store import document_id


class IngestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, records: list[dict]) -> tuple[int, list[int]]:
        job = IngestJob(
            requested=len(records),
            items=[IngestItem(record=record) for record in records],
        )
        self.session.add(job)
        await self.session.flush()

        job_id = job.id
        item_ids = [item.id for item in job.items]

        await self.session.commit()
        return job_id, item_ids

    async def progress(self, job_id: int) -> dict:
        items = (
            await self.session.scalars(
                select(IngestItem).where(IngestItem.job_id == job_id).order_by(IngestItem.id)
            )
        ).all()

        counts: dict[str, int] = {}
        dead_letter = []

        for item in items:
            counts[item.status] = counts.get(item.status, 0) + 1
            if item.status == "failed":
                dead_letter.append(
                    {
                        "id": item.id,
                        "record": item.record,
                        "attempts": item.attempts,
                        "error": item.error,
                    }
                )

        finished = all(item.status in {"done", "skipped", "failed"} for item in items)
        return {
            "job_id": job_id,
            "status": "finished" if finished else "running",
            "counts": counts,
            "pages": sum(item.pages for item in items),
            "dead_letter": dead_letter,
        }

    async def known_ids(self) -> set[str]:
        ids = set(await self.session.scalars(select(Document.external_id)))
        failures = await self.session.scalars(select(ParseFailure.sha256))
        ids.update(document_id(sha) for sha in failures)
        return ids

    async def failed_records(self) -> list[dict]:
        items = (
            await self.session.scalars(
                select(IngestItem).where(IngestItem.status == "failed").order_by(IngestItem.id)
            )
        ).all()
        return [dict(item.record) for item in items]

    async def open_item_ids(self) -> list[int]:
        rows = await self.session.scalars(
            select(IngestItem.id)
            .where(IngestItem.status.in_(["queued", "running"]))
            .order_by(IngestItem.id)
        )
        return list(rows)
