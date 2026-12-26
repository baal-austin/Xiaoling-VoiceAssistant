from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QComboBox,
    QToolButton,
    QSizePolicy,
)
from PySide6.QtCore import Qt, QSize
from .components import *


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(16)
        page.addWidget(PageHeader("系统设置", "配置应用外观、识别引擎、工具及集成行为"))

        def card(title, description, glyph):
            widget = Card()
            widget.box.setContentsMargins(18, 12, 18, 12)
            widget.box.setSpacing(9)
            widget.box.addWidget(SectionHeader(title, glyph))
            caption = QLabel(description)
            caption.setObjectName("caption")
            widget.box.addWidget(caption)
            page.addWidget(widget)
            return widget

        appearance = card("外观", "设置应用的主题外观", "settings")
        themes = QHBoxLayout()
        themes.setSpacing(16)
        self.theme_buttons = []
        for i, (title, glyph) in enumerate(
            [("跟随系统", "monitor"), ("浅色", "sun"), ("深色", "moon")]
        ):
            button = QToolButton()
            button.setProperty("lucide", glyph)
            button.setText(title)
            button.setIcon(icon(glyph, 32))
            button.setIconSize(QSize(30, 30))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setCheckable(True)
            button.setChecked(i == 0)
            button.setMinimumHeight(78)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            button.clicked.connect(lambda checked=False, n=i: self.select_theme(n))
            themes.addWidget(button)
            self.theme_buttons.append(button)
        appearance.box.addLayout(themes)
        engine = card("识别引擎", "管理语音识别引擎与模型", "layers")
        row = QHBoxLayout()
        row.setSpacing(24)
        for title, value, glyph in [
            ("当前引擎", "Vosk / CPU", "audio-lines"),
            ("当前设备", "读取设备中", "mic"),
        ]:
            column = QVBoxLayout()
            column.addWidget(SectionHeader(title, glyph))
            label = QLabel(value)
            label.setWordWrap(True)
            column.addWidget(label)
            if title == "当前引擎":
                self.engine_label = label
            self.device = label
            row.addLayout(column, 1)
        column = QVBoxLayout()
        column.addWidget(SectionHeader("识别模型", "layers"))
        self.models = QComboBox()
        self.models.setMinimumContentsLength(16)
        self.models.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        column.addWidget(self.models)
        row.addLayout(column, 1)
        engine.box.addLayout(row)
        engine.box.addWidget(PrimaryButton("管理本地识别模型", "layers"))
        tools = card("工具", "常用的录音与诊断工具", "wrench")
        row = QHBoxLayout()
        row.setSpacing(16)
        for text, glyph in [("录音 5 秒", "mic"), ("回放录音", "play"), ("环境诊断", "activity")]:
            row.addWidget(SecondaryButton(text, glyph), 1)
        tools.box.addLayout(row)
        integration = card("集成与行为", "应用的扩展集成与运行行为配置", "puzzle")
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)
        grid.addWidget(SecondaryButton("复制扩展令牌", "copy"), 0, 0)
        grid.addWidget(SecondaryButton("安装浏览器插件", "puzzle"), 1, 0)
        autostart = QWidget()
        autostart.setObjectName("autostartRow")
        autostart.setMinimumHeight(38)
        row = QHBoxLayout(autostart)
        row.setContentsMargins(14, 4, 14, 4)
        mark = QLabel()
        mark.setProperty("lucide", "power")
        mark.setPixmap(icon("power", 22).pixmap(22, 22))
        row.addWidget(mark)
        row.addWidget(QLabel("开机自动启动"))
        row.addStretch()
        row.addWidget(ToggleSwitch())
        grid.addWidget(autostart, 0, 1)
        grid.addWidget(SecondaryButton("功能说明", "book-open"), 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        integration.box.addLayout(grid)
        page.addStretch()
        self.setStyleSheet(
            "QToolButton{background:#fafafa;border:1px solid #d4d7db;border-radius:8px;padding:8px} QToolButton:checked{background:#dceafa;color:#075aaa;border-color:#a4b4c5} QComboBox{background:#fafbfc;border:1px solid #d9dee5;border-radius:8px;min-height:36px;padding:0 36px 0 12px} QComboBox:hover{border-color:#91abc5;background:white}  QComboBox QAbstractItemView{background:white;border:1px solid #d9dee5;padding:6px;selection-background-color:#e8f1fb;selection-color:#245a90;outline:0} QWidget#autostartRow{background:#fafafa;border:1px solid #d4d7db;border-radius:8px}"
        )

    def select_theme(self, index):
        for i, button in enumerate(self.theme_buttons):
            button.setChecked(i == index)
