"""The public preview does not contain a streaming audio backend."""
from api_backend import Problem


class PcmPlayback:
    def __init__(self, *args, **kwargs):
        raise Problem("未加载音频服务。")


def parts(text):
    return [text]
