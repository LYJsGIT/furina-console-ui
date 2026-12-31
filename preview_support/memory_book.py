"""Temporary editor data for the role page. No import, retrieval model or database."""
from dataclasses import dataclass
from hashlib import sha256
from types import SimpleNamespace

KIND = {"event": "近期经历", "preference": "长期偏好", "state": "仅今天"}
ROLE_LINK = "preview_role"


def role_key(data):
    return "preview"


def pinned_role(settings, role):
    return role


def normalized(value):
    return value.strip().casefold()


def digest(source, value):
    return sha256((source + "\n" + value).encode()).hexdigest()


@dataclass(frozen=True)
class Hit:
    key: str
    source: str
    text: str
    score: int = 1


class Book:
    error = erase_pending = False
    _state_version = 0

    def __init__(self, folder, data):
        self.role = role_key(data)
        self.background = "这是一段示例背景，可以在本次预览中修改。"
        self.state = {"recipient": None, "notes": []}
        self.info = {"archive": 0}
        self._mode = "local"

    def replace_background(self, value):
        self.background = value

    def mode(self, profile):
        return self._mode

    def recipient(self, profile):
        return "preview"

    def set_mode(self, key, profile, **kwargs):
        self._mode = key or "local"
        self.state["recipient"] = self.recipient(profile)

    def can_share_archive(self, profile):
        return False

    def notes(self):
        return list(self.state["notes"])

    def add(self, text, kind, muted=False):
        text = text.strip()
        if not text or len(text) > 300:
            raise ValueError("empty or long")
        if any(n["text"] == text for n in self.notes()):
            return False
        self.state["notes"].append(dict(key=digest(kind, text), text=text,
                                        kind=kind, pinned=False, muted=muted))
        self._state_version += 1
        return True

    def forget(self, key):
        self.state["notes"] = [n for n in self.notes() if n["key"] != key]
        self._state_version += 1

    def update(self, key, text, *, pinned, muted):
        row = next(n for n in self.notes() if n["key"] == key)
        row.update(text=text, pinned=pinned, muted=muted)
        self._state_version += 1

    def index(self, source):
        return SimpleNamespace(rows=self.background.splitlines(),
                               search=lambda query, **kw: self.search(query, source, **kw))

    def search(self, query, source, limit=10, **kwargs):
        if source == "lore":
            rows = [Hit(digest("lore", t), "lore", t) for t in self.background.splitlines()]
        else:
            rows = [Hit(n["key"], n["kind"], n["text"]) for n in self.notes()]
        return [row for row in rows if normalized(query) in normalized(row.text)][:limit]

    def browse_archive(self, limit):
        return self.search("", "notes", limit)

    def review_candidates(self, *args, **kwargs):
        return []

    def clear_private_view(self):
        pass

    def clear_long_term(self, **kwargs):
        self.state["notes"].clear()
        self._state_version += 1
        return True
