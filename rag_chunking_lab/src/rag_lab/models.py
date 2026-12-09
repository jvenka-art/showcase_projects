"""Small, vendor-independent contracts shared by the experiment and UI."""

from dataclasses import dataclass
from typing import Protocol


class Embedder(Protocol):
    identity: str
    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class Config:
    max_chars: int = 650
    min_chars: int = 100
    threshold: float = 0.65
    top_k: int = 3
    context_chars: int = 1950

    def __post_init__(self):
        if not 1 <= self.min_chars <= self.max_chars:
            raise ValueError("Require 1 <= min_chars <= max_chars")
        if not -1 <= self.threshold <= 1:
            raise ValueError("Similarity threshold must be between -1 and 1")
        if self.top_k < 1 or self.context_chars < 1:
            raise ValueError("Retrieval budgets must be positive")


@dataclass(frozen=True)
class Document:
    name: str
    text: str
    # Offsets refer to extracted Unicode text, not PDF geometry.
    pages: tuple[tuple[int, int, int], ...] = ()


@dataclass(frozen=True)
class Chunk:
    document: str
    start: int
    end: int
    text: str
    reason: str
    pages: tuple[int, ...]


@dataclass(frozen=True)
class Question:
    text: str
    document: str
    evidence: tuple[str, ...]
