from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QGridLayout,
    QScrollArea,
    QProgressBar,
    QStackedWidget,
)
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtCore import Qt
from pathlib import Path
from .components import *


class DashboardWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("小聆")
        self.resize(1240, 880)
        self.setMinimumSize(1080, 800)
        image = Path(__file__).resolve().parents[1] / "assets/xiaoling_256.png"
        self.setWindowIcon(QIcon(str(image)))
        shell = QWidget()
        shell.setObjectName("shell")
        root = QHBoxLayout(shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.pages.addWidget(scroll)
        body = QWidget()
        body.setObjectName("page")
        scroll.setWidget(body)
        page = QVBoxLayout(body)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(16)
        page.addWidget(PageHeader("首页概览", "小聆语音控制助手 · 用语音更高效地操作应用"))
        hero = Card()
        hero.box.setContentsMargins(24, 22, 24, 22)
        row = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(
            QPixmap(str(image)).scaled(
                64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        row.addWidget(logo)
        identity = QVBoxLayout()
        name = QLabel("小聆")
        name.setObjectName("heroTitle")
        identity.addWidget(name)
        listening = QLabel("监听已停止")
        listening.setStyleSheet("color:#39975d;font-weight:600")
        self.listen_label = listening
        identity.addWidget(listening)
        self.target = QLabel()
        identity.addWidget(self.target)
        row.addLayout(identity, 1)
        separator = QFrame()
        separator.setFrameShape(QFrame.VLine)
        separator.setStyleSheet("color:#dedede")
        row.addWidget(separator)
        info = QVBoxLayout()
        info.setContentsMargins(24, 0, 0, 0)
        info.setSpacing(18)
        self.engine_label = QLabel()
        info.addWidget(self.engine_label)
        self.device = QLabel()
        self.device.setWordWrap(True)
        info.addWidget(self.device)
        row.addLayout(info, 1)
        hero.box.addLayout(row)
        page.addWidget(hero)
        cards = QHBoxLayout()
        cards.setSpacing(16)
        for args in [
            ("麦克风", "待检测", "mic"),
            ("浏览器扩展", "待检测", "browser"),
            ("MuMu", "待检测", "phone"),
            ("识别引擎", "Vosk / CPU", "layers"),
        ]:
            card = StatusCard(*args)
            if args[2] == "mic":
                self.microphone_level = QProgressBar()
                self.microphone_level.setRange(0, 100)
                self.microphone_level.setValue(0)
                self.microphone_level.setTextVisible(False)
                self.microphone_level.setFixedHeight(6)
                self.microphone_level.setToolTip("实时输入音量")
                self.microphone_level.setStyleSheet(
                    "QProgressBar{border:0;background:#e5e8ec;border-radius:3px} QProgressBar::chunk{background:#6a95bd;border-radius:3px}"
                )
                card.box.addWidget(self.microphone_level)
            cards.addWidget(card)
        page.addLayout(cards)
        result = Card()
        heading = QHBoxLayout()
        heading.addWidget(SectionHeader("识别结果"))
        heading.addStretch()
        result.box.addLayout(heading)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        for i, (text, sample) in enumerate(
            zip(("原始文本", "纠正文本", "匹配指令", "执行结果"), ("",) * 4)
        ):
            label = QLabel(text)
            label.setFixedWidth(120)
            if i == 3:
                self.outcome = QLabel()
                self.outcome.setFixedWidth(22)
                grid.addWidget(self.outcome, i, 2)
            value = QLabel(sample)
            value.setObjectName("resultValue")
            value.setMinimumHeight(30)
            value.setContentsMargins(12, 0, 12, 0)
            grid.addWidget(label, i, 0)
            grid.addWidget(value, i, 1)
        grid.setColumnStretch(1, 1)
        result.box.addLayout(grid)
        page.addWidget(result)
        actions = Card()
        bar = QHBoxLayout()
        stop = PrimaryButton("停止监听", "mic")
        stop.setMinimumHeight(58)
        bar.addWidget(stop, 1)
        bar.addSpacing(28)
        test_text = QVBoxLayout()
        test_text.addWidget(SectionHeader("语音测试模式"))
        test_text.addWidget(QLabel("仅进行语音识别，不执行指令"))
        bar.addLayout(test_text, 1)
        bar.addWidget(ToggleSwitch())
        actions.box.addLayout(bar)
        self.summary = summary = QLabel(
            "›  诊断信息（摘要）       识别次数：0  |  匹配次数：0  |  识别错误：0  |  误触发：0"
        )
        summary.setObjectName("resultValue")
        summary.setMinimumHeight(44)
        summary.setContentsMargins(12, 0, 12, 0)
        actions.box.addWidget(summary)
        page.addWidget(actions)
        self.note = note = QLabel()
        note.setWordWrap(True)
        note.setObjectName("muted")
        page.addWidget(note)
        page.addStretch()
        self.setCentralWidget(shell)
        from .speech_page import SpeechPage

        speech_scroll = QScrollArea()
        speech_scroll.setWidgetResizable(True)
        speech_scroll.setFrameShape(QFrame.NoFrame)
        speech_scroll.setWidget(SpeechPage())
        self.pages.addWidget(speech_scroll)
        from .control_page import ControlPage
        from .launch_page import LaunchPage

        for page_type in (ControlPage, LaunchPage):
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.NoFrame)
            area.setWidget(page_type())
            self.pages.addWidget(area)
        from .logs_page import LogsPage

        log_scroll = QScrollArea()
        log_scroll.setWidgetResizable(True)
        log_scroll.setFrameShape(QFrame.NoFrame)
        log_scroll.setWidget(LogsPage())
        self.pages.addWidget(log_scroll)
        from .settings_page import SettingsPage

        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)
        settings_scroll.setFrameShape(QFrame.NoFrame)
        settings_scroll.setWidget(SettingsPage())
        self.pages.addWidget(settings_scroll)
        for index, button in enumerate(self.sidebar.items):
            button.clicked.connect(lambda checked=False, i=index: self.show_page(i))
        self.setStyleSheet(
            """QWidget{font-family:"Microsoft YaHei UI";font-size:14px;color:#25272b} QWidget#shell,QWidget#page,QScrollArea{background:#fafafa} QFrame#sidebar{background:#f4f4f4;border-right:1px solid #e0e0e0} QLabel#brand{font-size:24px;font-weight:700} QLabel#pageTitle{font-size:26px;font-weight:700} QLabel#caption{font-size:14px;color:#62666c} QLabel#muted{font-size:12px;color:#777c83} QFrame#card{background:#fff;border:1px solid #d9dce0;border-radius:10px} QLabel#sectionTitle{font-size:18px;font-weight:600} QLabel#heroTitle{font-size:20px;font-weight:600} QLabel#statusTitle{font-size:16px;font-weight:600} QPushButton{background:#fafafa;border:1px solid #d4d7db;border-radius:8px;padding:0 14px} QPushButton:hover{background:#edf2f8} QPushButton:disabled{color:#999da4;background:#f3f3f3} QPushButton#navigation{border:0;text-align:left;background:transparent;padding:0 10px} QPushButton#navigation:checked{background:#dceafa;color:#075aaa;font-weight:600} QPushButton#primary{background:#4a5665;color:white;border-color:#4a5665;font-weight:600} QPushButton#statusIcon{background:#f0f1f3;border:0} QLabel#fieldLabel{background:#f1f2f4;border-radius:6px;padding:6px 10px;font-weight:600} QLabel#resultValue{background:#eceef1;border-radius:6px} QLineEdit,QComboBox,QDoubleSpinBox{background:white;border:1px solid #d4d7db;border-radius:6px;min-height:30px;padding:2px 8px} QProgressBar{background:#e8e9ec;border:0;border-radius:5px} QProgressBar::chunk{background:#929aa4;border-radius:5px} QTableWidget{background:white;alternate-background-color:#f4f4f5;border:1px solid #e1e2e5;border-radius:6px} QHeaderView::section{background:#e6e7e9;border:0;padding:7px;text-align:left;font-weight:600}"""
        )

    def show_page(self, index):
        self.pages.setCurrentIndex(index)
        for i, button in enumerate(self.sidebar.items):
            button.setChecked(i == index)
