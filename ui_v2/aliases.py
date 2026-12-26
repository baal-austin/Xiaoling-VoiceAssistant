"""Edit one command's aliases without changing its canonical phrase."""
import json
import re
from core.parser import normalize, parse
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QHBoxLayout
from .components import PrimaryButton, SecondaryButton

FIELDS = ("phrases", "close_phrases", "show_phrases", "maximize_phrases")
PREFIXES = ("木木", "模拟器", "网页", "浏览器")


def update(path, service, settings, aliases, items, source, text):
    index, key = source
    base = aliases if index is None else items[index]
    main = base[key][0]
    clean = lambda value: normalize(value, settings.get("homophones", {}))
    reserved = {"确认关机", "确认重启", clean(main)}
    for i, item in enumerate(items):
        for field in FIELDS:
            if (i, field) != source:
                reserved.update(clean(p) for p in item.get(field, []))
    other = {k: v for k, v in aliases.items() if (None, k) != source}
    words = [main]
    seen = {clean(main)}
    for phrase in re.split("[;；]", text):
        word = clean(phrase)
        if not word or word in seen:
            continue
        if word.startswith(settings["wake_word"]) or (
            index is None and word.startswith(PREFIXES)
        ):
            raise ValueError("请去掉唤醒词或控制对象前缀")
        if (
            word in reserved
            or parse(word, other, require_wake=False)
            or (index is None and any(p + word in reserved for p in PREFIXES))
        ):
            raise ValueError(f"“{phrase}”与其他指令冲突，请换一个词")
        seen.add(word)
        words.append(
            word
            if index is None
            else phrase.strip()
            if normalize(phrase) == word
            else word
        )
    if (
        service.items() != items
        or json.loads(path.read_text(encoding="utf8")) != aliases
    ):
        raise ValueError("配置已被其他程序修改，请重新启动助手后编辑")
    if index is not None:
        updated = items.copy()
        updated[index] = {**base, key: words}
        service.save(updated)
        return aliases
    updated = {**aliases, key: words}
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)
    return updated


class AliasDialog(QDialog):
    def __init__(self, parent, main, words, save):
        super().__init__(parent)
        self.setWindowTitle("编辑同义词")
        self.setMinimumWidth(480)
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 20, 20, 20)
        box.setSpacing(12)
        box.addWidget(QLabel("主命令    " + main))
        self.field = QLineEdit(words)
        self.field.setPlaceholderText("多个说法用分号隔开")
        box.addWidget(self.field)
        self.note = QLabel("清空后只保留主命令。按回车保存，按 Esc 取消。")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        row = QHBoxLayout()
        row.addStretch()
        cancel = SecondaryButton("取消", "circle-x")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        submit = PrimaryButton("保存", "save")
        submit.setDefault(True)

        def commit():
            try:
                save(self.field.text())
            except (ValueError, OSError) as exc:
                self.note.setText(str(exc))
                return
            self.accept()

        submit.clicked.connect(commit)
        row.addWidget(cancel)
        row.addWidget(submit)
        box.addLayout(row)
        self.field.setFocus()
        self.field.setCursorPosition(len(words))
