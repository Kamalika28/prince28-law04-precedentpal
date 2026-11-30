from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from sqlalchemy import func, select

from precedentpal.config import get_settings
from precedentpal.db.models import Document, IngestItem, IngestJob, ParseFailure
from precedentpal.db.session import make_engine, make_sessionmaker

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "INGEST_REPORT.md"


async def generate_report() -> str:
    engine = make_engine(get_settings())
    sessions = make_sessionmaker(engine)

    try:
        async with sessions() as session:
            jobs = (
                await session.execute(
                    select(
                        IngestJob.id,
                        IngestJob.requested,
                        IngestItem.status,
                        func.count(IngestItem.id),
                        func.sum(IngestItem.attempts),
                    )
                    .outerjoin(IngestItem, IngestItem.job_id == IngestJob.id)
                    .group_by(IngestJob.id, IngestJob.requested, IngestItem.status)
                    .order_by(IngestJob.id, IngestItem.status)
                )
            ).all()

            documents = await session.scalar(select(func.count(Document.id)))
            distinct_documents = await session.scalar(
                select(func.count(func.distinct(Document.external_id)))
            )
            failures = (
                await session.execute(
                    select(ParseFailure.reason, func.count(ParseFailure.id))
                    .group_by(ParseFailure.reason)
                    .order_by(ParseFailure.reason)
                )
            ).all()

        lines = [
            "<!-- generated:start -->",
            "",
            "# Ingestion Report",
            "",
            "## Documents",
            "",
            f"- Documents: {documents}",
            f"- Distinct external IDs: {distinct_documents}",
            "",
            "## Jobs",
            "",
            "| Job | Requested | Status | Items | Attempts |",
            "|---:|---:|---|---:|---:|",
        ]

        for job_id, requested, status, count, attempts in jobs:
            lines.append(
                f"| {job_id} | {requested} | {status or 'none'} | {count} | {attempts or 0} |"
            )

        lines.extend(
            [
                "",
                "## Dead-letter failures",
                "",
                "| Reason | Files |",
                "|---|---:|",
            ]
        )

        for reason, count in failures:
            lines.append(f"| {reason} | {count} |")

        if not failures:
            lines.append("| None | 0 |")

        lines.extend(["", "<!-- generated:end -->"])

        return "\n".join(lines) + "\n"
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=REPORT)
    args = parser.parse_args()

    report = asyncio.run(generate_report())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
