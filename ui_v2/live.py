"""Bind the approved visual shell to the existing application callbacks."""
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QDoubleSpinBox,
    QCheckBox,
    QProgressBar,
)
from ui.main_window import MainWindow
from .home import DashboardWindow
from .components import ToggleSwitch

import json, logging, threading
from pathlib import Path
from PySide6.QtWidgets import (
    QApplication,
    QTableWidgetItem,
    QToolButton,
    QMessageBox,
    QSystemTrayIcon,
)
from PySide6.QtCore import Qt
from .components import StatusCard, DataTable, SearchBox
from .icon_loader import icon, set_dark
from core import autostart

ROOT = Path(__file__).resolve().parents[1]


from core import personal
from core.para import ParaWorker, interpreter


class Backend(MainWindow):
    def toggle(self):
        if self.worker or self.settings.get("engine") != "Paraformer":
            return super().toggle()
        self.worker = ParaWorker(
            self.settings["para_path"],
            self.microphone.currentData(),
            self.bridge.heard.emit,
            self.bridge.error.emit,
            self.bridge.level.emit,
            gain=self.gain.value(),
            corrections=self.settings.get("homophones", {}),
        )
        self.worker.profile = self.personal
        self.worker.start()

    def on_recognition(self, item):
        para = isinstance(item, dict) and item.get("engine") == "Paraformer"
        if isinstance(item, dict) and self.personal:
            import time

            text = item["corrected"]
            wake = self.settings["wake_word"]
            allowed = (
                self.settings.get("wake_mode") == "direct"
                or text.startswith(wake)
                or time.monotonic() < self.dispatcher.awake_until
            )
            if allowed or self.test_mode.isChecked():
                item["corrected"] = personal.resolve(
                    text,
                    self.personal,
                    self.dispatcher.aliases,
                    wake,
                    self.dispatcher.launchers,
                    item.get("template"),
                )
        if para and not self.test_mode.isChecked():
            text = item["corrected"]
            command = self.dispatcher.match_only(text)
            if (
                command
                and command.action in ("shutdown", "restart", "lock", "cancel_shutdown")
            ) or text in ("确认关机", "确认重启"):
                self.result.setText("Paraformer 无词级置信度，系统安全操作请使用 Vosk")
                return
            if (
                self.settings.get("wake_mode", "wake") == "wake"
                and not text.startswith(self.settings["wake_word"])
                and __import__("time").monotonic() >= self.dispatcher.awake_until
            ):
                self.result.setText("缺少唤醒词，未执行")
                return
        super().on_recognition(item)
        if para:
            self.details.setText(self.details.text().replace("置信度：0.00", "置信度：不提供"))

    def save_settings(self):
        try:
            path = ROOT / "config/settings.json"
            values = json.loads(path.read_text(encoding="utf8"))
            values.update(self.settings)
            model = Path(values["model_path"])
            if model.is_relative_to(ROOT):
                values["model_path"] = str(model.relative_to(ROOT).as_posix())
            tmp = path.with_suffix(".v2.tmp")
            tmp.write_text(
                json.dumps(values, ensure_ascii=False, indent=2), encoding="utf8"
            )
            tmp.replace(path)
        except Exception as exc:
            logging.exception("Settings save failed")
            self.result.setText("保存设置失败：" + str(exc))


class LiveWindow(DashboardWindow):
    picture = Signal(bytes, str)

    def __init__(self, settings, dispatcher):
        super().__init__()
        self.setWindowTitle("小聆")
        self.backend = Backend(settings, dispatcher)
        try:
            self.backend.personal = personal.load()
        except (OSError, ValueError):
            logging.exception("个人语音配置读取失败")
            self.backend.personal = {}
        self.backend.hide()
        self.backend.setWindowTitle("小聆后台服务")
        self.backend.key_shortcut.setParent(self)
        self.backend.tray.activated.connect(self.tray_click)
        self.backend.tray.contextMenu().actions()[0].triggered.disconnect()
        self.backend.tray.contextMenu().actions()[0].triggered.connect(self.restore)
        self.backend.tray.setToolTip("小聆语音助手")
        self.settings = settings
        self.dispatcher = dispatcher
        home = self.pages.widget(0).widget()
        labels = home.findChildren(QLabel)
        self.results = [
            label for label in labels if label.objectName() == "resultValue"
        ][:4]
        for label in self.results:
            label.setText("等待识别")

        for label in self.results:
            label.setWordWrap(True)
            label.setTextFormat(Qt.PlainText)
        self.cards = home.findChildren(StatusCard)
        self.listen_button = next(
            b for b in home.findChildren(QPushButton) if b.text() == "停止监听"
        )
        self.listen_button.clicked.connect(lambda: self.toggle_voice())
        self.retiring = None
        self.picture.connect(self.pick_position)
        self.backend.bridge.heard.connect(self.recognized)
        self.backend.bridge.launch_result.connect(self.feedback)
        self.backend.bridge.error.connect(self.feedback)
        self.backend.bridge.level.connect(self.microphone_level.setValue)
        voice = self.pages.widget(1).widget()
        combos = voice.findChildren(QComboBox)
        combos[0].clear()
        for i in range(self.backend.microphone.count()):
            combos[0].addItem(
                self.backend.microphone.itemText(i), self.backend.microphone.itemData(i)
            )
        combos[0].setCurrentIndex(self.backend.microphone.currentIndex())
        combos[0].currentIndexChanged.connect(self.backend.microphone.setCurrentIndex)
        combos[1].setCurrentText(
            {"wake": "唤醒词", "direct": "直接指令", "key": "快捷键"}.get(
                settings.get("wake_mode"), "唤醒词"
            )
        )
        combos[1].currentTextChanged.connect(
            lambda text: self.backend.set_wake_mode(
                {"唤醒词": "wake", "直接指令": "direct", "快捷键": "key"}[text]
            )
        )
        spins = voice.findChildren(QDoubleSpinBox)
        for source, target in zip(spins, (self.backend.gain, self.backend.confidence)):
            source.setValue(target.value())
            source.valueChanged.connect(target.setValue)
        edits = voice.findChildren(QLineEdit)
        word = next(e for e in edits if e.text() == "小助手")
        word.setText(settings["wake_word"])
        word.editingFinished.connect(
            lambda: (
                self.backend.wake_word_input.setText(word.text()),
                self.backend.save_wake_word(),
            )
        )
        expected = next(e for e in edits if "例如" in e.placeholderText())
        expected.textChanged.connect(self.backend.expected.setText)
        command = next(e for e in edits if "完整语音" in e.placeholderText())
        command.returnPressed.connect(lambda: self.backend.handle(command.text()))
        next(
            b for b in voice.findChildren(QPushButton) if b.text() == "提交"
        ).clicked.connect(lambda: self.backend.handle(command.text()))

        for switch in (home.findChild(ToggleSwitch), voice.findChild(QCheckBox)):
            switch.toggled.connect(self.backend.test_mode.setChecked)
            self.backend.test_mode.toggled.connect(switch.setChecked)
        self.voice_meter = voice.findChild(QProgressBar)
        self.backend.bridge.level.connect(self.voice_meter.setValue)
        self.commands = voice.findChild(DataTable)
        voice.personal.clicked.connect(self.enroll)
        voice.edit_video.clicked.connect(self.edit_video_words)
        self.commands.cellDoubleClicked.connect(self.edit_command_row)
        self.control = self.pages.widget(2).widget()
        self.control.run = self.manual
        self.launch = self.pages.widget(3).widget()
        self.launch.service = dispatcher.launchers
        self.launch.run = self.run_item
        self.launch.changed = self.refresh_items
        self.launch.saved = self.saved
        self.launch.reload()
        choice = self.control.choice
        selected = settings.get("selected_control_target", "auto")
        if selected == "browser":
            choice.setCurrentIndex(1)
        if selected == "emulator":
            choice.setCurrentText("MuMu 模拟器")
        choice.activated.connect(self.set_target)
        self.config = self.pages.widget(5).widget()
        self.config.models.activated.connect(self.select_model)
        self.models()
        callbacks = {
            "录音 5 秒": self.backend.record_test,
            "回放录音": self.backend.play_recording,
            "环境诊断": self.diagnose,
            "复制扩展令牌": self.copy_token,
            "安装浏览器插件": self.backend.install_browser_extension,
            "功能说明": self.backend.show_feature_help,
            "管理本地识别模型": self.manage,
        }
        for button in self.config.findChildren(QPushButton):
            if button.text() in callbacks:
                button.clicked.connect(callbacks[button.text()])
        self.startup = self.config.findChild(ToggleSwitch)
        self.startup.setChecked(autostart.is_enabled())
        self.startup.toggled.connect(self.set_startup)
        self.statusBar().setSizeGripEnabled(False)
        self.base_style = self.styleSheet()
        self.settings_style = self.config.styleSheet()
        for i, button in enumerate(self.config.theme_buttons):
            button.clicked.connect(lambda checked=False, n=i: self.theme(n))
        self.theme(self.backend.theme_choice.currentIndex(), False)
        QApplication.styleHints().colorSchemeChanged.connect(self.system_theme)
        self.last_result = ""
        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(self.sync)
        self.sync_timer.start(400)
        self.sync()

    def enroll(self):
        from .enrollment import Enrollment

        if self.backend.worker or self.retiring:
            QMessageBox.information(self, "个人语音录入", "请先在首页停止监听，待麦克风释放后再录入。")
            return
        if self.settings.get("engine") != "Paraformer" or not self.settings.get(
            "para_path"
        ):
            QMessageBox.information(self, "个人语音录入", "请先在系统设置中选择可用的 Paraformer 模型。")
            return
        dialog = Enrollment(self)
        if dialog.exec():
            self.feedback("个人语音配置已保存到本机")
        self.closing_enrollment = dialog
        self.retiring = dialog.worker
        self.restart = False
        self.listen_button.setEnabled(False)

    def edit_command_row(self, row, column):
        from .aliases import AliasDialog, update
        from .video_words import ACTIONS

        source = self.command_sources[row]
        if column != 2:
            if source[0] is None and source[1] in ACTIONS:
                self.edit_video_words()
            return

        def save(text):
            self.dispatcher.aliases = update(
                ROOT / "config/commands.json",
                self.launch.service,
                self.settings,
                self.dispatcher.aliases,
                self.launch.items,
                source,
                text,
            )
            if source[0] is None:
                self.refresh_items(self.launch.items)
            else:
                self.launch.reload()
            if self.backend.worker and not isinstance(self.backend.worker, ParaWorker):
                self.toggle_voice(True)
            self.feedback("同义词已保存")

        dlg = AliasDialog(
            self,
            self.commands.item(row, 1).text(),
            self.commands.item(row, 2).text(),
            save,
        )
        dlg.exec()
        dlg.deleteLater()

    def edit_video_words(self):
        from .video_words import VideoWords, save_video_words

        def save(entries):
            items = self.launch.service.items()
            self.dispatcher.aliases = save_video_words(
                ROOT / "config/commands.json", entries, items, self.settings
            )
            self.refresh_items(items)
            if self.backend.worker and not isinstance(self.backend.worker, ParaWorker):
                self.toggle_voice(True)
            self.feedback("视频语音词已保存，浏览器和模拟器均已更新")

        VideoWords(self, self.dispatcher.aliases, save).exec()

    def set_target(self, index):
        kind = self.control.choice.itemData(index)["type"]
        self.settings["selected_control_target"] = (
            kind if kind in ("browser", "emulator") else "auto"
        )
        self.backend.save_settings()

    def refresh_items(self, items):
        self.control.update_targets(items)
        from .video_words import ACTIONS

        rows = [(ACTIONS.get(k, k), v) for k, v in self.dispatcher.aliases.items()]
        self.command_sources = [(None, k) for k in self.dispatcher.aliases]
        for index, item in enumerate(items):
            for key, op in [
                ("phrases", "打开"),
                ("close_phrases", "关闭"),
                ("show_phrases", "显示"),
                ("maximize_phrases", "最大化"),
            ]:
                if item.get(key):
                    self.command_sources.append((index, key))
                    rows.append(
                        (
                            ("关闭" if item["type"] == "browser" else op) + item["name"],
                            item[key],
                        )
                    )
        self.commands.setRowCount(len(rows))
        for r, (key, words) in enumerate(rows):
            for c, text in enumerate(
                (key, words[0] if words else "", "；".join(words[1:]))
            ):
                cell = QTableWidgetItem(text)
                if c == 2:
                    cell.setToolTip((text + "\n" if text else "") + "双击编辑同义词，多个说法用分号隔开")
                self.commands.setItem(r, c, cell)

    def toggle_voice(self, restart=False):
        if self.retiring:
            return
        if not self.backend.worker:
            self.backend.toggle()
        else:
            self.retiring = self.backend.worker
            self.backend.toggle()
            self.restart = restart
            self.listen_button.setEnabled(False)
        self.sync()

    def saved(self):
        self.feedback("启动项及语音词已保存")
        if self.backend.worker:
            self.toggle_voice(True)

    def run_item(self, item, action):
        if self.backend.test_mode.isChecked():
            result = "测试模式：未执行控制"
        else:
            if action == "close" and item["type"] == "emulator":
                action = "stop"
            result = self.dispatcher.launchers.launch_async(dict(item, action=action))
        self.feedback(result)
        return result

    def manual(self, item, text):
        b = self.backend
        if text == "查看结果":
            QMessageBox.information(
                self,
                "网页诊断",
                "\n".join(
                    w.text()
                    for w in (
                        b.browser_status,
                        b.browser_details,
                        b.browser_trace,
                        b.result,
                    )
                ),
            )
            return
        if b.test_mode.isChecked():
            return self.feedback("测试模式：未执行控制")
        if text == "诊断视频":
            return b._enqueue_control("browser_diagnose", "当前标签")
        if text == "校准":
            return self.calibrate()
        launch = {"启动": "start", "关闭": "close", "显示在前台": "show", "窗口最大化": "maximize"}
        if text in launch:
            return self.run_item(item, launch[text])
        action = {
            "播放 / 暂停": "toggle",
            "下一集": "next",
            "上一集": "previous",
            "快进 5 秒": "forward",
            "快退 5 秒": "backward",
            "全屏": "fullscreen",
            "退出全屏": "exit_fullscreen",
        }[text]
        if item["type"] in ("browser", "auto"):
            b.manual_browser(action)
        elif item.get("package") == "com.phoenix.read":
            b.manual_emulator("play" if action == "toggle" else action)

    def calibrate(self):
        from PySide6.QtWidgets import QInputDialog

        action, ok = QInputDialog.getItem(
            self, "红果坐标校准", "选择按钮", ["播放", "暂停", "下一集", "上一集"], 0, False
        )
        if not ok:
            return
        key = {"播放": "play", "暂停": "pause", "下一集": "next", "上一集": "previous"}[action]
        self.feedback("正在读取红果短剧画面…")
        em = self.dispatcher.emulator

        def capture():
            try:
                app = em.foreground_app()
                if not app or app["package"] != "com.phoenix.read":
                    raise ValueError("请在模拟器中打开红果短剧")
                self.picture.emit(em.screenshot(), key)
            except Exception as exc:
                self.backend.bridge.launch_result.emit("校准失败：" + str(exc))

        threading.Thread(target=capture, daemon=True).start()

    def pick_position(self, data, key):
        from PySide6.QtWidgets import QDialog, QVBoxLayout
        from PySide6.QtGui import QPixmap
        from ui.main_window import ScreenshotLabel

        pix = QPixmap()
        if not pix.loadFromData(data):
            return self.feedback("校准失败：无效截图")
        dialog = QDialog(self)
        dialog.setWindowTitle("点击要校准的位置 · " + key)
        layout = QVBoxLayout(dialog)

        def selected(x, y):
            dialog.accept()

            def save():
                try:
                    self.dispatcher.emulator.calibrate("com.phoenix.read", key, x, y)
                    msg = "已保存通用校准坐标，红果专属手势参数保持不变"
                except Exception as exc:
                    msg = "校准失败：" + str(exc)
                self.backend.bridge.launch_result.emit(msg)

            threading.Thread(target=save, daemon=True).start()

        layout.addWidget(ScreenshotLabel(pix, selected))
        dialog.exec()
        dialog.deleteLater()

    def models(self):
        source = self.backend.model_choice
        combo = self.config.models
        combo.clear()
        default = ROOT / "models/vosk-model-small-cn-0.22"
        source.setItemData(0, ("Vosk", str(default)))
        current = ROOT / self.settings["model_path"]
        if not any(
            ROOT / source.itemData(i)[1] == current for i in range(source.count())
        ):
            source.addItem(current.name, ("Vosk", str(current)))
        for i in range(source.count()):
            engine, path = source.itemData(i)
            full = ROOT / path
            enabled = engine == "Vosk" and (full / "am/final.mdl").is_file()
            if engine == "Paraformer":
                enabled = bool(
                    interpreter(full)
                    and (full / "model.pt").is_file()
                    and (full / "config.yaml").is_file()
                )
            title = source.itemText(i).split("（")[0] if i else full.name
            combo.addItem(title + ("" if enabled else "（不可用）"), i)
            combo.model().item(i).setEnabled(enabled)
            if (
                engine == self.settings.get("engine", "Vosk")
                and full
                == (
                    Path(self.settings.get("para_path", ""))
                    if engine == "Paraformer"
                    else current
                )
                and enabled
            ):
                combo.setCurrentIndex(i)
        for name in ("Paraformer", "Whisper"):
            if not any(source.itemData(i)[0] == name for i in range(source.count())):
                combo.addItem(name + "（不可用，仅支持登记）")
                combo.model().item(combo.count() - 1).setEnabled(False)
        combo.setToolTip("Paraformer 需要 FunASR 环境和 model.pt，Whisper 仅支持登记")

    def manage(self):
        from .model_dialog import ModelDialog

        if ModelDialog(self, ROOT / "config/models.json").exec():
            self.backend.refresh_models()
            self.models()
            self.feedback("已登记模型路径，当前识别引擎保持不变")

    def select_model(self, index):
        if self.config.models.itemData(index) is None:
            return
        i = self.config.models.itemData(index)
        engine, path = self.backend.model_choice.itemData(i)
        if engine == "Paraformer":
            self.settings.update(engine=engine, para_path=str(ROOT / path))
            self.backend.save_settings()
            self.feedback("正在使用 Paraformer 配置，首次加载可能需要一分钟，系统安全指令仅支持 Vosk")
        elif engine == "Vosk":
            self.settings["engine"] = engine
            self.backend.select_model(i)
        else:
            return
        if self.backend.worker:
            self.toggle_voice(True)
        self.models()

    def copy_token(self):
        QApplication.clipboard().setText(self.dispatcher.browser.token)
        self.feedback("扩展令牌已复制")

    def set_startup(self, enabled):
        try:
            autostart.set_enabled(enabled, ROOT, "main_v2.py")
            self.settings["autostart"] = enabled
            self.backend.save_settings()
        except Exception as exc:
            self.startup.blockSignals(True)
            self.startup.setChecked(not enabled)
            self.startup.blockSignals(False)
            self.feedback(str(exc))

    def diagnose(self):
        from diagnose import report

        self.feedback("正在诊断…")

        def work():
            try:
                d = report()
                text = f"ADB 设备 {d['adb_devices']} · MuMu {d['mumu_running']} · 模型 {d['model']}"
            except Exception as exc:
                text = "诊断失败：" + str(exc)
            self.backend.bridge.launch_result.emit(text)

        threading.Thread(target=work, daemon=True).start()

    def system_theme(self, *args):
        if self.settings.get("theme", "system") == "system":
            self.theme(0, False)

    def theme(self, index, persist=True):
        dark = index == 2 or (
            index == 0
            and QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        set_dark(dark)
        self.config.select_theme(index)
        if persist:
            self.settings["theme"] = ("system", "light", "dark")[index]
            self.backend.save_settings()
        style = (
            self.base_style
            + """
        QStatusBar,QDialog,QMenu,QComboBox QAbstractItemView{background:white;color:#25272b}
        QToolButton,QWidget#autostartRow{background:#fafafa;border:1px solid #d4d7db;border-radius:8px;padding:6px}
        QToolButton:hover{background:#edf2f8}
        QToolButton:checked{background:#dceafa;color:#075aaa}
        QLabel#tableHeading{background:#eceef1;padding:10px;font-weight:600;border-radius:6px}
        QPushButton:!enabled,QToolButton:!enabled{color:#999da4}
        QPushButton[lucide="plus"],QPushButton[lucide="minus"]{padding:0}
        """
        )
        self.config.setStyleSheet("" if dark else self.settings_style)
        if dark:
            import re

            colors = {
                "#25272b": "#e7ebf1",
                "#62666c": "#b7c0cc",
                "#777c83": "#b2bac6",
                "#fafafa": "#191c21",
                "#f4f4f4": "#1f2329",
                "#fff": "#242830",
                "white": "#242830",
                "#dceafa": "#203f61",
                "#075aaa": "#93caff",
                "#edf2f8": "#304052",
                "#eceef1": "#30353e",
                "#f4f4f5": "#2a3038",
                "#e6e7e9": "#353c47",
                "#4a5665": "#405d7e",
                "#929aa4": "#7cabc9",
            }
            style = re.sub(
                r"#[a-f0-9]{6}|#fff|white", lambda m: colors.get(m[0], "#424854"), style
            )
            style += (
                "QPushButton#primary{color:white} QTableWidget{gridline-color:#444950}"
            )
        self.setStyleSheet(style)
        for w in (
            self.findChildren(QLabel)
            + self.findChildren(QPushButton)
            + self.findChildren(QToolButton)
        ):
            name = w.property("lucide")
            if not name:
                continue
            img = icon(
                name,
                32 if isinstance(w, QToolButton) else 24,
                "#ffffff" if w.objectName() == "primary" else None,
            )
            if isinstance(w, QLabel):
                w.setPixmap(img.pixmap(24, 24))
            else:
                w.setIcon(img)
        for search in self.findChildren(SearchBox):
            if search.actions():
                search.actions()[0].setIcon(icon("search"))

    def recognized(self, item):
        if isinstance(item, dict):
            text = item.get("corrected", "")
            cmd = self.dispatcher.match_only(text)
            launch = self.launch.service.match(
                text.removeprefix(self.settings["wake_word"])
            )
            self.results[0].setText(item.get("raw", ""))
            self.results[1].setText(text)
            self.results[2].setText(text if launch else cmd.action if cmd else "未匹配")
            self.note.setText(self.backend.details.text())
            if self.backend.test_mode.isChecked():
                self.feedback("测试模式：未执行控制")

    def feedback(self, text):
        self.backend.result.setText(text)
        self.results[3].setText(text)
        self.statusBar().showMessage(text, 8000)
        if any(word in text for word in ("失败", "错误", "成功", "已保存", "已复制", "未连接")):
            glyph = (
                "circle-x"
                if any(word in text for word in ("失败", "错误", "未连接"))
                else "circle-check"
            )
            self.outcome.setProperty("lucide", glyph)
            self.outcome.setPixmap(icon(glyph, 20).pixmap(20, 20))
        else:
            self.outcome.clear()
            self.outcome.setProperty("lucide", None)
        self.last_result = text
        editor = getattr(self.launch, "editor", None)
        if editor and editor.isVisible():
            editor.message.setText(text)

    def sync(self):
        b = self.backend
        if self.retiring and not self.retiring.thread.is_alive():
            self.retiring = None
            if getattr(self, "closing_enrollment", None):
                self.closing_enrollment.deleteLater()
                self.closing_enrollment = None
            self.listen_button.setEnabled(True)
            if self.restart:
                b.toggle()
        active = bool(b.worker)
        engine = self.settings.get("engine", "Vosk") + " / CPU"
        self.engine_label.setText("识别引擎：" + engine)
        self.config.engine_label.setText(engine)
        loading = isinstance(b.worker, ParaWorker) and not b.worker.ready
        self.listen_label.setText(
            "模型加载中…" if loading else "正在监听" if active else "监听已停止"
        )
        if self.listen_label.property("active") != active:
            self.listen_label.setProperty("active", active)
            self.listen_label.setStyleSheet(
                "color:#39975d;font-weight:600" if active else "font-weight:600"
            )
        self.listen_button.setText("停止监听" if active else "开始监听")
        if not active:
            self.microphone_level.setValue(0)
            self.voice_meter.setValue(0)
        if b.result.text() != self.last_result:
            self.feedback(b.result.text())
        self.summary.setText("诊断信息（摘要）    " + b.stats.text())
        mic = b.microphone.currentText().split(": ", 1)[-1]
        self.device.setText("当前设备：" + mic)
        self.config.device.setText(mic)
        self.listen_button.setToolTip(b.status.text())
        selected = self.settings.get("selected_control_target", "auto")
        self.target.setText(
            "语音目标：" + {"browser": "浏览器视频", "emulator": "MuMu 模拟器"}.get(selected, "自动选择")
        )
        browser = b.home_browser.text()
        for card, value in zip(
            self.cards,
            (
                "加载中" if loading else "监听中" if active else "未监听",
                browser,
                b._emulator_status,
                engine,
            ),
        ):
            card.value.setText(value)
        obj = self.control.choice.currentData()
        state = {
            "browser": browser,
            "android": b._emulator_status,
            "emulator": b._emulator_status,
        }.get(obj["type"], "")
        self.control.state.setText(self.control.choice.currentText() + "  " + state)
        self.pages.widget(4).widget().set_service(
            b.control_thread.is_alive() and self.dispatcher.browser.thread.is_alive()
        )

    def tray_click(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.restore()

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        self.hide()
        event.ignore()

    def release_resources(self):
        self.sync_timer.stop()
        if self.retiring:
            self.retiring.wait()
        self.backend.browser_timer.stop()
        self.backend.release_resources()
