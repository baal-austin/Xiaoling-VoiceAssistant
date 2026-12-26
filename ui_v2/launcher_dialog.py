from PySide6.QtCore import Signal
from .icon_loader import icon
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QComboBox,
    QLineEdit,
    QCheckBox,
    QLabel,
    QFileDialog,
    QInputDialog,
)
from .components import Card, SectionHeader, PrimaryButton, SecondaryButton


class LauncherEditor(QDialog):
    packages = Signal(object)

    def __init__(self, parent=None, item=None):
        super().__init__(parent)
        self.setWindowTitle("启动项编辑")
        self.resize(660, 650)
        self.setWindowIcon(icon("pencil" if item else "plus"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        basic = Card()
        basic.box.addWidget(SectionHeader("基础信息", "layers"))
        form = QFormLayout()
        form.setVerticalSpacing(6)
        self.kind = QComboBox()
        self.kind.addItems(["网站", "安卓 APP", "Windows 软件"])
        form.addRow("类型", self.kind)
        self.name = QLineEdit()
        self.name.setPlaceholderText("启动项名称")
        form.addRow("名称 *", self.name)
        self.target_label = QLabel()
        self.target = QLineEdit()
        self.choose = SecondaryButton("选择网址", "link")
        self.choose.clicked.connect(self.choose_target)
        row = QHBoxLayout()
        row.addWidget(self.target, 1)
        row.addWidget(self.choose)
        form.addRow(self.target_label, row)
        basic.box.addLayout(form)
        layout.addWidget(basic)
        speech = Card()
        speech.box.addWidget(SectionHeader("语音指令", "mic"))
        form = QFormLayout()
        form.setVerticalSpacing(6)
        self.phrases = {}
        for key, label, hint in [
            ("open", "打开语音词 *", "打开微信；启动微信"),
            ("close", "关闭语音词", "关闭微信；退出微信"),
            ("show", "显示语音词", "显示微信"),
            ("maximize", "最大化语音词", "最大化窗口"),
        ]:
            edit = QLineEdit()
            edit.setPlaceholderText(hint)
            self.phrases[key] = edit
            form.addRow(label, edit)
        speech.box.addLayout(form)
        layout.addWidget(speech)
        advanced = Card()
        advanced.box.addWidget(SectionHeader("高级设置", "settings"))
        form = QFormLayout()
        self.hotkey = QLineEdit()
        self.hotkey.setPlaceholderText("例如：Ctrl+Alt+W")
        form.addRow("软件唤醒快捷键", self.hotkey)
        self.disable = QCheckBox("禁止最大化（仅在必要时使用）")
        form.addRow(self.disable)
        advanced.box.addLayout(form)
        layout.addWidget(advanced)
        for card in (basic, speech, advanced):
            card.box.setContentsMargins(16, 10, 16, 10)
            card.box.setSpacing(8)
        self.message = QLabel("多个语音词请用分号分隔")
        self.message.setWordWrap(True)
        self.buttons = {}
        self.packages.connect(self.pick)
        self.message.setObjectName("muted")
        layout.addWidget(self.message)
        buttons = QHBoxLayout()
        for text, glyph in [
            ("添加", "plus"),
            ("保存修改", "save"),
            ("测试启动", "play"),
            ("测试关闭", "square"),
            ("删除", "trash-2"),
        ]:
            button = (
                PrimaryButton(text, glyph)
                if text == "保存修改"
                else SecondaryButton(text, glyph)
            )
            self.buttons[text] = button
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.kind.currentIndexChanged.connect(self.update_target)
        self.update_target()

        self.original = item or {}
        self.keys = dict(
            open="phrases",
            close="close_phrases",
            show="show_phrases",
            maximize="maximize_phrases",
        )
        if item:
            kind = item["type"]
            if kind == "emulator":
                self.kind.addItem("MuMu 模拟器")
                self.kind.setCurrentIndex(3)
                self.kind.setEnabled(False)
            else:
                self.kind.setCurrentIndex(self.types.index(kind))
            self.name.setText(item["name"])
            self.target.setText(item.get(self.fields[self.kind.currentIndex()], ""))
            for k, entry in self.phrases.items():
                entry.setText("；".join(item.get(self.keys[k], [])))
            self.hotkey.setText(item.get("wake_hotkey", ""))
            self.disable.setChecked(item.get("disable_maximize", False))
        for title in self.buttons:
            self.buttons[title].setVisible(
                bool(item)
                if title in ("保存修改", "删除")
                else not item
                if title == "添加"
                else True
            )

    types = ("website", "android", "windows", "emulator")
    fields = ("url", "package", "path", "")

    def value(self):
        import re
        from urllib.parse import urlsplit
        from pathlib import Path

        idx = self.kind.currentIndex()
        data = dict(self.original, name=self.name.text().strip(), type=self.types[idx])
        for key in self.fields[:3]:
            data.pop(key, None)
        target = self.target.text().strip().strip('"')
        if idx == 0 and (
            urlsplit(target).scheme not in ("https", "http")
            or not urlsplit(target).hostname
        ):
            raise ValueError("请填写完整的 HTTP 或 HTTPS 网址")
        if idx == 1 and not re.fullmatch(r"[\w]+(?:\.[\w]+)+", target):
            raise ValueError("请填写有效的应用包名")
        if idx == 2 and (
            not Path(target).is_absolute() or not target.lower().endswith(".exe")
        ):
            raise ValueError("请选择完整的 EXE 路径")
        if idx != 3:
            data[self.fields[idx]] = target
        for k, entry in self.phrases.items():
            values = list(
                dict.fromkeys(
                    x.strip() for x in re.split("[；;]", entry.text()) if x.strip()
                )
            )
            if values or self.keys[k] in data:
                data[self.keys[k]] = values
        if not data["name"] or not data.get("phrases"):
            raise ValueError("请填写名称和打开语音词")
        if self.hotkey.text().strip():
            data["wake_hotkey"] = self.hotkey.text().strip()
        else:
            data.pop("wake_hotkey", None)
        if self.disable.isChecked() or "disable_maximize" in data:
            data["disable_maximize"] = self.disable.isChecked()
        return data

    def update_target(self):
        idx = self.kind.currentIndex()
        for w in (self.target_label, self.target, self.choose):
            w.setVisible(idx != 3)
        if idx == 3:
            return

        label, button, hint, glyph = [
            ("网站 URL *", "选择网址", "https://v.qq.com/", "link"),
            ("应用包名 *", "选择应用", "com.phoenix.read", "smartphone"),
            ("程序路径 *", "选择软件", "选择完整 EXE 文件", "folder-open"),
        ][self.kind.currentIndex()]
        self.target_label.setText(label)
        self.choose.setText(button)
        self.choose.setProperty("lucide", glyph)
        self.choose.setIcon(icon(glyph))
        self.target.clear()
        self.target.setPlaceholderText(hint)

    def choose_target(self):
        kind = self.kind.currentIndex()
        if kind == 2:
            path, _ = QFileDialog.getOpenFileName(
                self, "选择软件", "", "Windows 程序 (*.exe)"
            )
            if path:
                self.target.setText(path)
        elif kind == 0:
            url, ok = QInputDialog.getText(
                self, "选择网址", "输入完整网址", text=self.target.text()
            )
            if ok:
                self.target.setText(url)
        else:
            import threading

            self.message.setText("正在读取可启动应用…")
            self.choose.setEnabled(False)

            def query():
                try:
                    result = self.service.installed_packages()
                except Exception as e:
                    result = str(e)
                try:
                    self.packages.emit(result)
                except RuntimeError:
                    pass

            threading.Thread(target=query, daemon=True).start()

    def pick(self, result):
        self.choose.setEnabled(True)
        if not self.isVisible() or self.kind.currentIndex() != 1:
            return
        self.message.setText("")
        if not isinstance(result, list) or not result:
            self.message.setText(str(result or "未找到应用，请检查 MuMu 连接"))
            return
        package, ok = QInputDialog.getItem(self, "选择应用", "应用包名", result, 0, False)
        if ok:
            self.target.setText(package)
