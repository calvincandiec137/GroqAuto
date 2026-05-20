from itertools import cycle
from groq import AsyncGroq, RateLimitError
from typing import Callable, Optional


class AsyncRotatingGroq:
    def __init__(self, api_keys: list[str], on_rotate: Optional[Callable[[int], None]] = None):
        if not api_keys:
            raise ValueError("At least one API key is required")
        self._keys = api_keys
        self._cycle = cycle(range(len(api_keys)))
        self._current_index = next(self._cycle)
        self._on_rotate = on_rotate
        self._client = AsyncGroq(api_key=self._keys[self._current_index])

    def _rotate(self):
        self._current_index = next(self._cycle)
        self._client = AsyncGroq(api_key=self._keys[self._current_index])
        if self._on_rotate:
            self._on_rotate(self._current_index)

    @property
    def chat(self):
        return _ChatProxy(self)

    @property
    def audio(self):
        return self._client.audio

    @property
    def models(self):
        return self._client.models

    @property
    def embeddings(self):
        return self._client.embeddings


class _ChatProxy:
    def __init__(self, rotator: AsyncRotatingGroq):
        self._rotator = rotator

    @property
    def completions(self):
        return _CompletionsProxy(self._rotator)


class _CompletionsProxy:
    def __init__(self, rotator: AsyncRotatingGroq):
        self._rotator = rotator

    async def create(self, **kwargs):
        tried = 0
        total = len(self._rotator._keys)
        while tried < total:
            try:
                return await self._rotator._client.chat.completions.create(**kwargs)
            except RateLimitError:
                tried += 1
                if tried < total:
                    self._rotator._rotate()
                else:
                    raise RateLimitError("All API keys are rate limited")
