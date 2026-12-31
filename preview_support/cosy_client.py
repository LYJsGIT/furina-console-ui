"""Inert model state for the voice page."""
import asyncio


class PreviewEngine:
    process = sample = device = paused = None
    ready = False
    lock = asyncio.Lock()

    async def stop(self):
        pass


engine = PreviewEngine()
