"""Compatibility imports for the ingestion storage module."""

from precedentpal.ingest.store import (
    document_id,
    failed_paths,
    parsed_ids,
    save_document,
    save_failure,
)

__all__ = [
    "document_id",
    "failed_paths",
    "parsed_ids",
    "save_document",
    "save_failure",
]
