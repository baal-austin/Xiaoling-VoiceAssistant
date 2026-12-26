from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QLineEdit,
    QTableWidget,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QPainter, QPixmap, QIcon

from .icon_loader import icon


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(20, 18, 20, 18)
        self.box.setSpacing(14)


class SectionHeader(QWidget):
    def __init__(self, text, name=None):
        super().__init__()
        name = name or {
            "输入设备": "mic",
            "识别策略": "layers",
            "测试输入": "audio-lines",
            "指令展示": "list",
            "识别结果": "audio-lines",
            "语音测试模式": "info",
        }.get(text, "layers")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        mark = QLabel()
        mark.setProperty("lucide", name)
        mark.setPixmap(icon(name).pixmap(26, 26))
        row.addWidget(mark)
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        row.addWidget(label)
        row.addStretch()


class PageHeader(QWidget):
    def __init__(self, title, description):
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(7)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        box.addWidget(heading)
        caption = QLabel(description)
        caption.setObjectName("caption")
        box.addWidget(caption)


class IconButton(QPushButton):
    def __init__(self, text, name="control"):
        super().__init__(text)
        self.setProperty("lucide", name)
        self.setIcon(icon(name))
        self.setIconSize(QSize(22, 22))
        self.setMinimumHeight(38)


class PrimaryButton(IconButton):
    def __init__(self, text, name="control"):
        super().__init__(text, name)
        self.setObjectName("primary")
        self.setIcon(icon(name, color="#ffffff"))


class SecondaryButton(IconButton):
    pass


class NavigationItem(IconButton):
    def __init__(self, text, name, selected=False):
        super().__init__(text, name)
        self.setCheckable(True)
        self.setChecked(selected)
        self.setObjectName("navigation")
        self.setMinimumHeight(48)


class Sidebar(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(180)
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 24, 12, 18)
        box.setSpacing(12)
        brand = QLabel("小聆")
        brand.setObjectName("brand")
        box.addWidget(brand)
        caption = QLabel("语音控制你的电脑")
        caption.setObjectName("muted")
        box.addWidget(caption)
        box.addSpacing(20)
        self.items = []
        for text, name in [
            ("首页概览", "home"),
            ("语音识别", "mic"),
            ("手动控制", "control"),
            ("快捷启动", "launch"),
            ("运行日志", "log"),
            ("系统设置", "settings"),
        ]:
            button = NavigationItem(text, name, text == "首页概览")
            self.items.append(button)
            box.addWidget(button)
        box.addStretch()
        box.addWidget(QLabel("就绪"))


class StatusCard(Card):
    def __init__(self, title, value, name):
        super().__init__()
        row = QHBoxLayout()
        mark = QLabel()
        mark.setProperty("lucide", name)
        mark.setAlignment(Qt.AlignCenter)
        mark.setPixmap(icon(name).pixmap(24, 24))
        mark.setObjectName("statusIcon")
        mark.setFixedSize(48, 48)
        row.addWidget(mark)
        texts = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("statusTitle")
        texts.addWidget(title_label)
        self.value = QLabel(value)
        texts.addWidget(self.value)
        row.addLayout(texts)
        row.addStretch()
        self.box.addLayout(row)


class SettingRow(QWidget):
    def __init__(self, label, control):
        super().__init__()
        box = QHBoxLayout(self)
        box.addWidget(QLabel(label))
        box.addWidget(control)


class ToggleSwitch(QPushButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setObjectName("switch")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(42, 24)
        self.toggled.connect(self.update)

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QColor

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#3476b9" if self.isChecked() else "#dce1e7"))
        painter.drawRoundedRect(self.rect(), 12, 12)
        painter.setBrush(QColor("white"))
        painter.drawEllipse(21 if self.isChecked() else 3, 3, 18, 18)


class ThemeSelector(QWidget):
    pass


class DataTable(QTableWidget):
    pass


class SearchBox(QLineEdit):
    def __init__(self):
        super().__init__()
        self.setPlaceholderText("搜索…")
