from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QComboBox,
    QToolButton,
    QSizePolicy,
)
from PySide6.QtCore import Qt, QSize
from .components import *


class ControlPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(24)
        page.addWidget(PageHeader("手动控制", "用于在不使用语音的情况下，直接控制视频或应用窗口"))
        target = Card()
        row = QHBoxLayout()
        row.addWidget(QLabel("控制对象"))
        choice = QComboBox()
        self.choice = choice
        choice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        choice.setMinimumWidth(240)
        row.addWidget(choice)
        row.addStretch()
        state = QVBoxLayout()
        state.addWidget(SectionHeader("当前目标状态", "activity"))
        self.state = QLabel()
        state.addWidget(self.state)
        row.addLayout(state)
        row.addStretch()
        target.box.addLayout(row)
        page.addWidget(target)
        self.grid = QGridLayout()
        self.grid.setSpacing(24)
        page.addLayout(self.grid)
        page.addStretch()
        self.choice.currentIndexChanged.connect(self.render)

    def update_targets(self, items):
        old = self.choice.currentText()
        self.choice.blockSignals(True)
        self.choice.clear()
        self.choice.addItem("自动选择（手动控制浏览器）", dict(type="auto"))
        self.choice.addItem("浏览器视频", dict(type="browser"))
        for kind in ("emulator", "android", "windows"):
            for item in items:
                if item["type"] == kind:
                    self.choice.addItem(
                        "MuMu 模拟器" if kind == "emulator" else item["name"], item
                    )
        self.choice.setCurrentText(old)
        self.choice.blockSignals(False)
        self.render()

    def render(self):
        grid = self.grid
        while grid.count():
            widget = grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        obj = self.choice.currentData()
        if not obj:
            return
        kind = obj["type"]
        self.state.setText(self.choice.currentText())

        groups = [
            (
                "播放控制",
                "控制视频的播放与剧集切换",
                "play",
                [("播放 / 暂停", "play"), ("下一集", "skip-forward"), ("上一集", "skip-back")],
            ),
            (
                "进度控制",
                "快速调整视频播放进度",
                "fast-forward",
                [("快进 5 秒", "fast-forward"), ("快退 5 秒", "rewind")],
            ),
            (
                "显示控制",
                "控制视频的显示模式",
                "monitor",
                [("全屏", "maximize"), ("退出全屏", "minimize")],
            ),
            (
                "诊断",
                "检测视频状态并查看结果",
                "audio-lines",
                [("诊断视频", "activity"), ("查看结果", "file-text")],
            ),
        ]
        if kind not in ("browser", "auto"):
            playback = groups[0]
            groups = [
                ("应用控制", "启动或关闭当前应用", "power", [("启动", "power"), ("关闭", "square")])
            ]
            if kind in ("windows", "emulator"):
                groups.append(
                    (
                        "窗口控制",
                        "切换到应用窗口",
                        "monitor",
                        [("显示在前台", "app-window"), ("窗口最大化", "maximize")],
                    )
                )
            elif obj.get("package") == "com.phoenix.read":
                groups.extend(
                    [playback, ("坐标校准", "按当前画面保存按钮位置", "settings", [("校准", "wrench")])]
                )
        for i, (title, description, name, actions) in enumerate(groups):
            card = Card()
            card.box.addWidget(SectionHeader(title, name))
            caption = QLabel(description)
            caption.setObjectName("caption")
            card.box.addWidget(caption)
            buttons = QHBoxLayout()
            buttons.setSpacing(12)
            for text, glyph in actions:
                button = QToolButton()
                button.setProperty("lucide", glyph)
                button.clicked.connect(
                    lambda checked=False, t=text, item=obj: self.run(item, t)
                )
                if text == "窗口最大化" and obj.get("disable_maximize"):
                    button.setEnabled(False)
                    button.setToolTip("启动项设置已禁用最大化")
                button.setText(text)
                button.setIcon(icon(glyph, 32))
                button.setIconSize(QSize(30, 30))
                button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                button.setMinimumHeight(92)
                button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                buttons.addWidget(button)
            card.box.addLayout(buttons)
            grid.addWidget(card, i // 2, i % 2)
