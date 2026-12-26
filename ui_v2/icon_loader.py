from functools import lru_cache
from pathlib import Path
from PySide6.QtCore import Qt, QByteArray, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

ALIASES = {
    "home": "house",
    "control": "gamepad-2",
    "launch": "rocket",
    "log": "file-text",
    "browser": "globe",
    "phone": "smartphone",
    "stop": "square",
}
_dark = False


def set_dark(value):
    global _dark
    _dark = bool(value)


@lru_cache(maxsize=512)
def _render(name, size, color):
    path = Path(__file__).parent / "icons" / "ant" / (name + ".svg")
    data = path.read_text(encoding="utf-8").replace("currentColor", color)
    # Ant outlined paths are filled silhouettes; inherit the requested tint.
    data = (
        data.replace("<svg ", f'<svg fill="{color}" ', 1)
        if "fill=" not in data.partition("<svg")[2].partition(">")[0]
        else data
    )
    renderer = QSvgRenderer(QByteArray(data.encode()))
    if not renderer.isValid():
        raise ValueError(f"Invalid SVG: {path}")
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def icon(name, size=24, color=None):
    name = ALIASES.get(name, name)
    normal = color or ("#e0e5ec" if _dark else "#50565e")
    result = QIcon()
    accent = "#93caff" if _dark else "#0863b7"
    for mode, state, tint in [
        (QIcon.Normal, QIcon.Off, normal),
        (QIcon.Active, QIcon.Off, "#2581c4"),
        (QIcon.Selected, QIcon.On, accent),
        (QIcon.Normal, QIcon.On, accent),
        (QIcon.Disabled, QIcon.Off, "#989fa8"),
    ]:
        result.addPixmap(_render(name, size, tint), mode, state)
    return result

