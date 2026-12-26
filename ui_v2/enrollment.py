import base64, copy, io, wave, winsound
from PySide6.QtCore import Signal, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QListWidget,
    QCheckBox,
    QDoubleSpinBox,
    QProgressBar,
    QMessageBox,
)
from core.para import ParaWorker
from core import personal
from core.parser import normalize, parse
from .components import SectionHeader, PrimaryButton, SecondaryButton
from .video_words import ACTIONS


class Enrollment(QDialog):
    heard = Signal(object)
    failed = Signal(str)
    level = Signal(int)

    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("个人语音录入与测试")
        self.resize(670, 640)
        self.b = window.backend
        self.profile = copy.deepcopy(self.b.personal)
        self.profile.setdefault("rules", {})
        self.profile.setdefault("samples", {})
        self.counts = {}
        self.mode = None
        self.worker = None
        self.serial = 0
        self.ready = False
        self.audio = None
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(10)
        box.addWidget(SectionHeader("1  选择要控制的动作", "mic"))
        self.target = QComboBox()
        for k, title in ACTIONS.items():
            self.target.addItem(title, k)
        for item in window.launch.service.items():
            if item.get("action", "start") == "start" and item.get("phrases"):
                self.target.addItem(
                    item["phrases"][0] + "（仅文字纠错）", "open:" + item["phrases"][0]
                )
        box.addWidget(self.target)
        self.guide = QLabel()
        self.guide.setWordWrap(True)
        box.addWidget(self.guide)
        self.meter = QProgressBar()
        self.meter.setFormat("麦克风音量  %p%")
        box.addWidget(self.meter)
        self.message = QLabel("正在加载 Paraformer，请稍候…")
        self.message.setWordWrap(True)
        box.addWidget(self.message)

        def row():
            layout = QHBoxLayout()
            box.addLayout(layout)
            return layout

        def button(layout, text, glyph, fn, primary=False):
            btn = (PrimaryButton if primary else SecondaryButton)(text, glyph)
            btn.setAutoDefault(False)
            btn.clicked.connect(fn)
            layout.addWidget(btn)
            return btn

        bar = row()
        self.record = button(bar, "录入一次", "mic", lambda: self.arm("record"), True)
        self.test = button(bar, "测试一次", "play", lambda: self.arm("test"))
        button(bar, "试听", "audio-lines", self.play)
        button(bar, "删除录音", "trash-2", self.remove)
        self.list = QListWidget()
        box.addWidget(self.list)
        self.enabled = QCheckBox("启用声音模板（每个视频动作至少录 3 次）")
        self.enabled.setChecked(self.profile.get("enabled", False))
        box.addWidget(self.enabled)
        box.addWidget(QLabel("3  点击「测试一次」再说一遍。这里不会执行操作。满意后保存，回首页开始监听。"))
        advanced = SecondaryButton("识别错了？展开纠错词典和高级设置", "settings")
        advanced.setCheckable(True)
        box.addWidget(advanced)
        from PySide6.QtWidgets import QWidget

        panel = QWidget()
        panel.hide()
        advanced.toggled.connect(panel.setVisible)
        outer = box
        outer.addWidget(panel)
        box = QVBoxLayout(panel)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(QLabel("例如把「下一集」听成「下一季」，选中这条录音，点「确认纠错」。识别正确就跳过。"))
        bar = row()
        self.word = QLineEdit()
        self.word.setPlaceholderText("输入误识别词，例如 下一季")
        bar.addWidget(self.word)
        button(bar, "确认纠错", "plus", self.add)
        button(bar, "删除纠错", "trash-2", self.drop)
        self.rules = QComboBox()
        bar = row()
        bar.addWidget(self.rules, 1)
        button(bar, "导入词典", "folder-open", self.import_words)
        button(bar, "导出词典", "save", self.export_words)
        bar = row()
        bar.addStretch()
        bar.addWidget(QLabel("距离上限（越小越严格）"))
        self.limit = QDoubleSpinBox()
        self.limit.setRange(0.25, 0.85)
        self.limit.setSingleStep(0.05)
        self.limit.setValue(self.profile.get("threshold", 0.65))
        bar.addWidget(self.limit)
        box = outer
        self.stats = QLabel()
        box.addWidget(self.stats)
        bar = row()
        button(bar, "取消", "circle-x", self.reject)
        button(bar, "保存并关闭", "save", self.commit, True)
        self.target.currentIndexChanged.connect(self.refresh)
        self.list.currentRowChanged.connect(self.suggest)
        self.rules.currentTextChanged.connect(self.word.setText)
        self.heard.connect(self.receive)
        self.failed.connect(self.error)
        self.level.connect(self.meter.setValue)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.expire)
        self.refresh()
        self.worker = ParaWorker(
            self.b.settings["para_path"],
            self.b.microphone.currentData(),
            self.heard.emit,
            self.failed.emit,
            self.level.emit,
            gain=self.b.gain.value(),
            corrections=self.b.settings.get("homophones", {}),
        )
        self.worker.training = True
        self.worker.start()
        self.timer.start(200)

    def check(self):
        if self.worker.ready:
            self.timer.stop()
            self.ready = True
            self.message.setText("麦克风已就绪。点击录入后再开口，不用说唤醒词或设备前缀。")
            self.buttons()

    def buttons(self):
        self.target.setEnabled(not self.mode)
        self.record.setEnabled(self.ready and not self.mode and len(self.samples) < 5)
        self.test.setEnabled(self.ready and not self.mode)

    def refresh(self):
        self.key = self.target.currentData()
        self.samples = self.profile["samples"].setdefault(self.key, [])
        video = self.key in ACTIONS
        self.enabled.setVisible(video)
        self.prompt = self.b.dispatcher.aliases[self.key][0] if video else self.key[5:]
        self.guide.setText(
            f"2  点击「录入一次」，说「{self.prompt}」，说完停顿一秒。"
            + ("重复 3 次后勾选下方声音模板。" if video else "启动应用仅支持文字纠错，录一次即可。")
        )
        if self.ready:
            self.message.setText("请点击录入或测试，再说出目标词。")
        self.list.clear()
        for i, s in enumerate(self.samples):
            self.list.addItem(f"录音 {i+1}    {s['text'] or '未识别文字'}")
        self.rules.clear()
        self.rules.addItems(
            [k for k, v in self.profile["rules"].items() if v == self.key]
        )
        self.word.clear()
        n, ok, wrong, ms = self.counts.setdefault(self.key, [0, 0, 0, 0])
        self.stats.setText(
            f"已录 {len(self.samples)}/5    测试 {n} 次    匹配 {ok} 次    错配 {wrong} 次    正确率 {ok/n:.0%}    最近 {ms} 毫秒"
            if n
            else f"已录 {len(self.samples)}/5    暂无测试记录"
        )
        self.buttons()

    def arm(self, mode):
        self.serial += 1
        self.worker.ticket = self.serial
        self.mode = mode
        self.buttons()
        self.message.setText(f"正在{'录入' if mode=='record' else '测试'}，请说「{self.prompt}」…")
        self.timeout.start(12000)

    def expire(self):
        self.worker.ticket = 0
        self.mode = None
        self.buttons()
        self.message.setText("未收到有效语音，请检查音量后重试")

    def error(self, text):
        self.ready = False
        self.timer.stop()
        self.timeout.stop()
        self.mode = None
        self.buttons()
        self.message.setText(text)

    def receive(self, item):
        if not self.mode or item["ticket"] != self.serial:
            return
        self.worker.ticket = 0
        mode = self.mode
        self.mode = None
        self.timeout.stop()
        self.buttons()
        text = item["corrected"]
        if mode == "record":
            try:
                s = personal.sample(item["pcm"], item["features"], text)
            except ValueError as exc:
                self.message.setText(str(exc))
                return
            self.samples.append(s)
            self.refresh()
            self.list.setCurrentRow(len(self.samples) - 1)
            n = len(self.samples)
            hint = (
                "如有误，请展开纠错词典。"
                if self.key not in ACTIONS
                else f"请再录 {3-n} 次。"
                if n < 3
                else "已够 3 次，请勾选声音模板并测试。"
            )
            self.message.setText(f"听到「{text or '未识别文字'}」。" + hint)
            return
        self.profile["threshold"] = self.limit.value()
        template = (
            personal.match(item["features"], self.profile)
            if self.enabled.isChecked()
            else None
        )
        d = self.b.dispatcher
        result = personal.resolve(
            text,
            self.profile,
            d.aliases,
            self.b.settings["wake_word"],
            d.launchers,
            template,
        )
        cmd = d.match_only(result)
        launch = d.launchers.match(result)
        key = (
            "open:" + launch["phrases"][0]
            if launch and result in launch["phrases"]
            else cmd.action
            if cmd
            else None
        )
        counts = self.counts[self.key]
        counts[0] += 1
        counts[1] += int(key == self.key)
        counts[2] += int(bool(key) and key != self.key)
        counts[3] = item["latency_ms"]
        self.refresh()
        self.message.setText(
            f"识别为 {text}    匹配结果 {result or '无'}    "
            + ("正确" if key == self.key else "未命中")
        )

    def suggest(self, i):
        if i >= 0:
            self.word.setText(self.samples[i]["text"])

    def play(self):
        i = self.list.currentRow()
        if i < 0:
            return self.message.setText("请先选择录音")
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(base64.b64decode(self.samples[i]["audio"]))
        import threading

        threading.Thread(
            target=winsound.PlaySound,
            args=(buf.getvalue(), winsound.SND_MEMORY),
            daemon=True,
        ).start()

    def remove(self):
        i = self.list.currentRow()
        if i >= 0:
            self.samples.pop(i)
            self.refresh()

    def add(self):
        word = normalize(self.word.text(), self.b.settings.get("homophones", {}))
        d = self.b.dispatcher
        if (
            not word
            or word.startswith((self.b.settings["wake_word"], "木木", "网页", "浏览器", "模拟器"))
            or word in ("确认关机", "确认重启")
            or d.match_only(word)
            or d.launchers.match(word)
            or word in self.profile["rules"]
        ):
            return self.message.setText("词为空、已有指令或包含前缀，请换一个词")
        self.profile["rules"][word] = self.key
        self.refresh()
        self.message.setText("已添加纠错，请保存后生效")

    def export_words(self):
        from PySide6.QtWidgets import QFileDialog
        import json
        from pathlib import Path

        path, _ = QFileDialog.getSaveFileName(
            self, "仅导出文字纠错", "个人纠错.json", "JSON (*.json)"
        )
        if path:
            try:
                Path(path).write_text(
                    json.dumps(self.profile["rules"], ensure_ascii=False, indent=2),
                    encoding="utf8",
                )
            except OSError as exc:
                self.message.setText(str(exc))

    def import_words(self):
        from PySide6.QtWidgets import QFileDialog
        import json
        from pathlib import Path

        path, _ = QFileDialog.getOpenFileName(self, "导入文字纠错", "", "JSON (*.json)")
        if not path:
            return
        try:
            rules = json.loads(Path(path).read_text(encoding="utf8"))
            valid = {self.target.itemData(i) for i in range(self.target.count())}
            if not isinstance(rules, dict):
                raise ValueError("需要 JSON 词典")
            d = self.b.dispatcher
            for text, key in rules.items():
                if (
                    not isinstance(key, str)
                    or key not in valid
                    or not text
                    or normalize(text) != text
                    or text.startswith(
                        (self.b.settings["wake_word"], "网页", "浏览器", "木木", "模拟器")
                    )
                    or text in ("确认关机", "确认重启")
                    or d.match_only(text)
                    or d.launchers.match(text)
                    or self.profile["rules"].get(text, key) != key
                ):
                    raise ValueError("无效或冲突的纠错词：" + text)
            if (
                QMessageBox.question(
                    self, "确认导入", "\n".join(f"{k} → {v}" for k, v in rules.items())
                )
                == QMessageBox.Yes
            ):
                self.profile["rules"].update(rules)
                self.refresh()
        except (ValueError, OSError) as exc:
            self.message.setText(str(exc))

    def drop(self):
        self.profile["rules"].pop(self.rules.currentText(), None)
        self.refresh()

    def commit(self):
        self.profile.update(
            enabled=self.enabled.isChecked(), threshold=self.limit.value()
        )
        try:
            personal.save(self.profile)
        except OSError as exc:
            self.message.setText(str(exc))
            return
        self.b.personal = self.profile
        self.accept()

    def done(self, result):
        self.timer.stop()
        self.timeout.stop()
        self.mode = None
        if self.worker:
            self.worker.stop()
        super().done(result)
