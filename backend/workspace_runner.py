"""Backward-compatible imports for the workspace bounded context."""

from .domains.workspace import (
    WorkspaceService,
    command_for_file,
    detect_run_options,
    run_subprocess,
)

__all__ = ["WorkspaceService", "command_for_file", "detect_run_options", "run_subprocess"]
