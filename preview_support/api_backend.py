"""Offline form state. The preview never opens a URL or accepts a credential."""
from pathlib import Path


class Problem(Exception):
    pass


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.data = dict(
            size=360, opacity=100, skin="look-fufu", volume=75, bubble=True,
            duration=10, persona="你是芙宁娜，一位活泼的桌面伙伴。", notes="",
            profile="本地接口", profiles={}, voice={}, pinned=True,
        )

    def save(self, **changes):
        self.data.update(changes)

    def chat(self):
        return self.data["profiles"].get(self.data["profile"], {})


def pack(url, model, key, prior, kind, limit=1024, voice=""):
    if key:
        raise Problem("离线预览无需密钥，请留空。")
    if not model.strip() or (kind == "voice" and not voice.strip()):
        raise Problem("请填写演示用的模型名和音色名。")
    suffix = "/audio/speech" if kind == "voice" else "/chat/completions"
    return dict(url=url.strip().rstrip("/").removesuffix(suffix) + suffix,
                model=model.strip(), secret="", limit=limit, voice=voice.strip())


def same_credential(first, second):
    return first.get("url") == second.get("url")


async def models(*args, **kwargs):
    return ["preview-chat", "preview-voice"]


async def call(*args, **kwargs):
    raise Problem("离线预览没有连接服务。可直接体验页面操作。")
