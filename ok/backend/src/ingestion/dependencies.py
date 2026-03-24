"""FastAPI dependency injection for the ingestion module."""

from __future__ import annotations

import os

from fastapi import UploadFile

from src.ingestion.exceptions import (
    MAX_FILE_SIZE_BYTES,
    SUPPORTED_EXTENSIONS,
    FileTooLargeError,
    UnsupportedFileTypeError,
)

# Map of supported extensions to expected MIME types
ALLOWED_CONTENT_TYPES: dict[str, list[str]] = {
    ".txt": ["text/plain"],
    ".pdf": ["application/pdf"],
    ".docx": [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ],
}


def validate_file_extension(filename: str | None) -> str:
    """Validate file extension and return the normalized extension.

    Raises UnsupportedFileType if extension is not in the allowlist.
    """
    if not filename:
        raise UnsupportedFileTypeError("")

    _, ext = os.path.splitext(filename.lower())
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFileTypeError(ext if ext else "(none)")
    return ext


async def validate_upload_file(file: UploadFile) -> tuple[bytes, str]:
    """Validate an uploaded file for extension and size.

    Returns (file_bytes, extension) on success.
    Raises UnsupportedFileType or FileTooLarge on validation failure.
    """
    ext = validate_file_extension(file.filename)

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise FileTooLargeError()

    return contents, ext
