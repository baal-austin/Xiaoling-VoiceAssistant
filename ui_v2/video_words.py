import json
import re
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QLabel,
)
from core.parser import normalize, parse
from .components import SectionHeader, PrimaryButton, SecondaryButton

ACTIONS = {"pause": "暂停", "play": "播放", "next": "下一集", "previous": "上一集"}


def save_video_words(path, entries, launchers, settings):
    aliases = json.loads(path.read_text(encoding="utf8"))
    corrections = settings.get("homophones", {})
    reserved = {"确认关机", "确认重启", settings["wake_word"]}
    for item in launchers:
        for key in ("phrases", "close_phrases", "show_phrases", "maximize_phrases"):
            reserved.update(normalize(p, corrections) for p in item.get(key, []))
    other = {k: v for k, v in aliases.items() if k not in ACTIONS}
    for key, title in ACTIONS.items():
        words = list(
            dict.fromkeys(
                normalize(p, corrections)
                for p in re.split("[;；]", entries[key])
                if normalize(p, corrections)
            )
        )
        if not words:
            raise ValueError(f"请为“{title}”保留至少一个语音词")
        for word in words:
            if word.startswith((settings["wake_word"], "网页", "浏览器", "木木", "模拟器")):
                raise ValueError(f"“{word}”请去掉唤醒词或设备前缀")
            if parse(word, other, require_wake=False) or any(
                prefix + word in reserved for prefix in ("", "网页", "浏览器", "模拟器", "木木")
            ):
                raise ValueError(f"“{word}”与其他指令冲突，请换一个词")
            reserved.add(word)
        aliases[key] = words
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(aliases, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)
    return aliases


class VideoWords(QDialog):
    def __init__(self, parent, aliases, save):
        super().__init__(parent)
        self.setWindowTitle("编辑视频语音词")
        self.setMinimumWidth(540)
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 20)
        box.setSpacing(14)
        box.addWidget(SectionHeader("浏览器和安卓模拟器共用语音词", "mic"))
        box.addWidget(QLabel("第一个词为主命令，其他词用分号隔开。无需填写唤醒词或设备前缀。"))
        form = QFormLayout()
        self.fields = {}
        for key, title in ACTIONS.items():
            field = QLineEdit("；".join(aliases.get(key, [])))
            self.fields[key] = field
            form.addRow(title, field)
        box.addLayout(form)
        self.message = QLabel("红果短剧的播放和暂停均为点击画面切换状态。")
        self.message.setWordWrap(True)
        box.addWidget(self.message)
        row = QHBoxLayout()
        row.addStretch()
        cancel = SecondaryButton("取消", "circle-x")
        cancel.clicked.connect(self.reject)
        cancel.setAutoDefault(False)
        row.addWidget(cancel)
        self.submit = PrimaryButton("保存语音词", "save")
        self.submit.setDefault(True)

        def commit():
            try:
                save({key: field.text() for key, field in self.fields.items()})
            except (ValueError, OSError) as e:
                self.message.setText(str(e))
                return
            self.accept()

        self.submit.clicked.connect(commit)
        row.addWidget(self.submit)
        box.addLayout(row)
