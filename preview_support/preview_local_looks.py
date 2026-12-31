"""Use the console's vector glyphs in place of the original skin artwork."""
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel
from PySide6.QtCore import QTimer

SOURCE = Path(__file__).parent
LOCAL_PRESETS = {
    "look-fufu": ("芙宁娜", "person"),
    "look-march": ("三月", "shirt"),
    "look-summer": ("芙宁娜 · 猫耳夏日", "palette"),
}


def reviewed():
    return {}, {name: name for name in LOCAL_PRESETS}, ()


class LocalLooks:
    def __init__(self, directory):
        from legacy_ui import nav_glyph
        self.images = {}
        for name, (_, glyph) in LOCAL_PRESETS.items():
            path = Path(directory) / (name + ".png")
            pixmap = nav_glyph(glyph).pixmap(QSize(240, 240))
            if not pixmap.save(str(path)):
                raise OSError("Cannot render preview glyph")
            self.images[name] = SimpleNamespace(idles=[path], icon=nav_glyph(glyph))

    def load(self, name):
        return self.images[name]


class StaticPet(QLabel):
    """Only a static UI placeholder. No animation engine, hooks or tray."""
    def __init__(self, skin, extent):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.skin = skin
        self.extent = extent
        self.closed = False
        self.movie = None
        self.clock = QTimer(self)
        self.visual = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedSize(extent, extent)

    @staticmethod
    def valid_extent(value):
        if not 10 <= value <= 1000:
            raise ValueError(value)
        return value

    def install(self, skin, _):
        self.movie = True
        self.skin = skin
        self.set_extent(self.extent)
        return True

    def set_extent(self, extent):
        self.extent = self.valid_extent(extent)
        self.setFixedSize(extent, extent)
        self.setPixmap(self.skin.icon.pixmap(QSize(extent, extent)))

    def closeEvent(self, event):
        self.closed = True
        super().closeEvent(event)
