import re
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QCheckBox,
    QTableWidgetItem,
    QHeaderView,
    QApplication,
    QLineEdit,
)
from .components import *


class LogsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(20)
        page.addWidget(PageHeader("运行日志", "查看应用运行日志、诊断信息与命令历史记录"))
        toolbar = Card()
        row = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(14)
        self.search = SearchBox()
        self.search.setPlaceholderText("搜索日志内容（如：启动、错误、命令等）")
        self.search.addAction(icon("search"), QLineEdit.LeadingPosition)
        self.search.setMinimumHeight(36)
        left.addWidget(self.search)
        options = QHBoxLayout()
        self.errors = QCheckBox("仅显示错误")
        options.addWidget(self.errors)
        self.level = QComboBox()
        self.level.addItems(["全部", "INFO", "WARNING", "ERROR", "CRITICAL", "DEBUG"])
        options.addWidget(self.level)
        self.level.currentTextChanged.connect(self.refresh)
        options.addSpacing(8)
        options.addWidget(QLabel("自动滚动"))
        self.autoscroll = ToggleSwitch()
        self.autoscroll.setChecked(True)
        options.addWidget(self.autoscroll)
        options.addStretch()
        clear = SecondaryButton("清空", "trash-2")
        copy = SecondaryButton("复制", "copy")
        options.addWidget(clear)
        options.addWidget(copy)
        left.addLayout(options)
        row.addLayout(left, 3)
        summary = QVBoxLayout()
        summary.setContentsMargins(20, 0, 0, 0)
        self.count = SectionHeader("最近错误数", "info")
        summary.addWidget(self.count)
        self.service = SectionHeader("服务状态：检测中", "layers")
        summary.addWidget(self.service)
        row.addLayout(summary, 1)
        toolbar.box.addLayout(row)
        page.addWidget(toolbar)
        listing = Card()
        self.table = DataTable(0, 3)
        self.table.setHorizontalHeaderLabels(["时间", "级别", "日志内容"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(DataTable.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setMinimumHeight(440)
        listing.box.addWidget(self.table)
        page.addWidget(listing, 1)

        self.path = Path(__file__).resolve().parents[1] / "logs/assistant.log"
        self.records = []
        self.position = 0
        self.file_id = None
        self.search.textChanged.connect(self.refresh)
        self.errors.toggled.connect(self.refresh)
        clear.clicked.connect(self.clear_view)
        copy.clicked.connect(self.copy_visible)
        self.timer = QTimer(self)
        self.timer.timeout.connect(lambda: self.poll() if self.isVisible() else None)
        self.timer.start(1000)
        self.autoscroll.toggled.connect(self.refresh)
        self.refresh()

    def set_service(self, running):
        self.service.findChild(QLabel, "sectionTitle").setText(
            "服务状态：" + ("运行中" if running else "已停止")
        )

    def showEvent(self, event):
        super().showEvent(event)
        self.poll()

    def poll(self):
        try:
            stat = self.path.stat()
            if self.file_id != stat.st_ino or stat.st_size < self.position:
                self.file_id = stat.st_ino
                self.position = 0
            if self.position == stat.st_size:
                return
            with self.path.open("rb") as f:
                f.seek(max(self.position, stat.st_size - 192000))
                data = f.read()
                complete = data.rfind(b"\n") + 1
                self.position = f.tell() - len(data) + complete
        except OSError:
            return
        for line in data[:complete].decode("utf8", "replace").splitlines():
            match = re.match(
                r"(?:(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) )?(INFO|WARNING|ERROR|DEBUG|CRITICAL)(?::[^:]*:| )(.*)",
                line,
            )
            if match:
                self.records.append((match[1] or "—", match[2], match[3]))
            elif self.records:
                date, level, msg = self.records[-1]
                self.records[-1] = (date, level, msg + "\n" + line)
        self.records = self.records[-500:]
        self.refresh()

    def refresh(self):
        errors = ("ERROR", "CRITICAL")
        self.count.findChild(QLabel, "sectionTitle").setText(
            "最近错误数：" + str(sum(r[1] in errors for r in self.records))
        )
        needle = self.search.text().casefold()
        rows = [
            r
            for r in self.records
            if needle in " ".join(r).casefold()
            and (
                r[1] in errors
                if self.errors.isChecked()
                else self.level.currentText() in ("全部", r[1])
            )
        ]
        self.level.setEnabled(not self.errors.isChecked())
        self.visible_records = rows
        pos = self.table.verticalScrollBar().value()
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(r, c, item)
        self.table.setUpdatesEnabled(True)
        self.table.setWordWrap(False)
        for c, width in enumerate((190, 100)):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.Fixed)
            self.table.setColumnWidth(c, width)
        if self.autoscroll.isChecked():
            self.table.scrollToBottom()
        else:
            self.table.verticalScrollBar().setValue(pos)

    def clear_view(self):
        self.poll()
        self.records = []
        self.refresh()

    def copy_visible(self):
        QApplication.clipboard().setText(
            "\n".join("\t".join(row) for row in self.visible_records)
        )
