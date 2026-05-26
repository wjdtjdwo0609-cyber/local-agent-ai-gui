"""Team management bounded context public API."""

from .application.registry import TeamRegistry
from .domain.models import AgentSlot, Team

__all__ = ["AgentSlot", "Team", "TeamRegistry"]

