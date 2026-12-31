"""UI placeholders only. No account or message transport."""
from ._config import QQError


class QQBridge:
    running = False
    reactions = None

    def __init__(self, folder):
        self.folder = folder

    async def stop(self):
        pass


class QQHistory:
    def __init__(self, *args):
        raise QQError("离线预览没有私聊记录。")
