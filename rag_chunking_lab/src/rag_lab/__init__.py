"""Independent experiment library; no UI imports or SQLEmbedder dependencies."""

from .chunking import chunk_document
from .experiment import benchmark, retrieve
from .models import Config, Document, Question

__all__ = ["Config", "Document", "Question", "benchmark", "chunk_document", "retrieve"]
