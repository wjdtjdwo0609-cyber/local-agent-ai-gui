"""Backward-compatible import for the SQLite persistence adapter."""

from .infrastructure.persistence import Storage

__all__ = ["Storage"]

