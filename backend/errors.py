"""Shared error types for the Sardi Sathi backend."""

from __future__ import annotations


class UpstreamError(Exception):
    """Raised when an external data source fails or sends unusable data."""

    def __init__(self, service: str, message: str) -> None:
        super().__init__(message)
        self.service = service
        self.message = message
