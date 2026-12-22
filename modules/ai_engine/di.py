from dishka import Provider, Scope, provide

from modules.ai_engine.contracts import ITaskExtractor
from modules.ai_engine.infrastructure.qwen_extractor import QwenTaskExtractorService


class AIEngineProvider(Provider):
    """Dishka DI provider for AI Engine module."""

    @provide(scope=Scope.APP)
    def provide_task_extractor(self) -> ITaskExtractor:
        return QwenTaskExtractorService()
