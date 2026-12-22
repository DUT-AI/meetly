"""Public contract for the AI Engine module.

Other modules MUST import AI abstractions and extraction result entities
exclusively from here rather than from internal submodules (`domain`,
`infrastructure`, `training`, `benchmarks`).
"""

from modules.ai_engine.domain.entities import (
    AlignmentMethod,
    ExtractedTask,
    TaskExtractionResult,
)
from modules.ai_engine.domain.interfaces import ITaskExtractor

__all__ = [
    "AlignmentMethod",
    "ExtractedTask",
    "ITaskExtractor",
    "TaskExtractionResult",
]
