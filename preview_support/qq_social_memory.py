from qq_candidate import QQError


def model_key(store):
    return "preview"


def speech_key(store):
    return "preview"


class SocialBook:
    def __init__(self, *args, **kwargs):
        raise QQError("预览版不访问账号记录。")
