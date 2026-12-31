"""Only the labels are needed by the voice page."""
from api_backend import Problem

DEFAULT_VOICE = "cosy3"
LOCAL = {
    "yaoyao": ("瑶瑶 · 系统女声", ""),
    "huihui": ("慧慧 · 系统女声", ""),
    "kangkang": ("康康 · 系统男声", ""),
}
PREVIEW = "你好，旅行者。这里是离线预览。"


async def synthesize(*args, **kwargs):
    raise Problem("离线预览没有语音服务。")
