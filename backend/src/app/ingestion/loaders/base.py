from __future__ import annotations

from abc import ABC, abstractmethod


class BaseLoader(ABC):
    @abstractmethod
    def load(self, file_path: str) -> str:
        """Extract plain text from the file. Returns the full text content."""
