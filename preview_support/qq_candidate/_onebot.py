from ._config import QQError

IDLE_PATH = RESUMED_PATH = ""
NO_LISTENER = UNAVAILABLE = "离线预览没有 QQ 连接。"


def offline(*args, **kwargs):
    raise QQError(UNAVAILABLE)


OneBot = text_segment = voice_segment = offline
