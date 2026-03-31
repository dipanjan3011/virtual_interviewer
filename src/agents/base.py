"""
Base agent class for the Virtual Interviewer.

All agents inherit from BaseAgent. It provides consistent logging
and a standard execute() interface. No framework — just a convention.
"""

import logging
from abc import ABC, abstractmethod


class BaseAgent(ABC):
    """Abstract base for all interview agents."""

    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def execute(self, **kwargs):
        """Execute the agent's single responsibility. Subclasses must implement."""
        ...

    def _handle_error(self, e: Exception, context: str = "") -> dict:
        """Consistent error formatting across agents."""
        msg = f"{self.__class__.__name__} error"
        if context:
            msg += f" ({context})"
        msg += f": {str(e)}"
        self.logger.error(msg)
        return {"error": msg}
