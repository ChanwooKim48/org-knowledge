"""Domain-specific exceptions for the ingestion module."""

from __future__ import annotations

SUPPORTED_EXTENSIONS = [".txt", ".pdf", ".docx"]
MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50MB
MAX_FILE_SIZE_DISPLAY = "50MB"


class UnsupportedFileTypeError(Exception):
    """Raised when an uploaded file has an unsupported extension."""

    def __init__(self, extension: str) -> None:
        self.extension = extension
        self.detail = (
            f"File type {extension} is not supported. "
            f"Supported formats: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
        super().__init__(self.detail)


class FileTooLargeError(Exception):
    """Raised when an uploaded file exceeds the size limit."""

    def __init__(self) -> None:
        self.detail = f"File size exceeds the {MAX_FILE_SIZE_DISPLAY} limit"
        super().__init__(self.detail)


class ExtractionError(Exception):
    """Raised when text extraction from a document fails."""

    def __init__(self, detail: str = "Failed to extract text from document") -> None:
        self.detail = detail
        super().__init__(detail)
