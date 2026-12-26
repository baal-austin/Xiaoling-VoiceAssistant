"""Local model references only. Never copy or load weights here."""
import json
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QComboBox,
    QLineEdit,
    QFileDialog,
    QLabel,
    QListWidget,
)
from .components import PrimaryButton, SecondaryButton, SectionHeader


def register(file, engine, name, raw):
    path = Path(raw.strip().strip('"')).expanduser()
    if not path.is_absolute():
        raise ValueError("请输入完整路径")
    if engine == "Paraformer":
        if path.is_file() and path.name in ("model.pt", "model.onnx"):
            path = path.parent
        if (
            not any((path / f).is_file() for f in ("model.pt", "model.onnx"))
            or not (path / "config.yaml").is_file()
        ):
            raise ValueError("请选择包含 model.pt 或 model.onnx 和 config.yaml 的模型目录")
    elif engine == "Vosk":
        if not (path / "am/final.mdl").is_file():
            raise ValueError("请选择包含 am/final.mdl 的 Vosk 目录")
    elif engine == "Whisper":
        if not path.is_file() and not (path / "config.json").is_file():
            raise ValueError("请选择模型文件或包含 config.json 的目录")
    else:
        raise ValueError("未知引擎")
    records = json.loads(file.read_text(encoding="utf8")) if file.exists() else []
    name = name.strip() or (
        path.parents[1].name if path.parent.name == "snapshots" else path.name
    )
    if any(Path(r["path"]).resolve() == path.resolve() for r in records):
        raise ValueError("该路径已登记")
    records.append(dict(name=name, engine=engine, path=str(path)))
    temp = file.with_suffix(".json.tmp")
    temp.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(file)


class ModelDialog(QDialog):
    def __init__(self, parent, file):
        super().__init__(parent)
        self.setWindowTitle("管理本地识别模型")
        self.resize(700, 430)
        box = QVBoxLayout(self)
        box.setSpacing(14)
        box.addWidget(SectionHeader("已登记模型", "layers"))
        listing = QListWidget()
        for r in json.loads(file.read_text(encoding="utf8")) if file.exists() else []:
            listing.addItem(f"{r['engine']} · {r['name']}\n{r['path']}")
        listing.itemClicked.connect(lambda item: listing.setToolTip(item.text()))
        box.addWidget(listing)
        form = QFormLayout()
        self.engine = QComboBox()
        self.engine.addItems(["Paraformer", "Vosk", "Whisper"])
        form.addRow("识别引擎", self.engine)
        self.name = QLineEdit()
        self.name.setPlaceholderText("可选，留空使用模型名称")
        form.addRow("显示名称", self.name)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setPlaceholderText("粘贴完整路径或点击浏览")
        row.addWidget(self.path)
        browse = SecondaryButton("浏览目录", "folder-open")
        row.addWidget(browse)
        browse.clicked.connect(lambda: self.choose(False))
        pick = SecondaryButton("选择文件", "file-text")
        row.addWidget(pick)
        pick.clicked.connect(lambda: self.choose(True))
        form.addRow("模型路径", row)
        box.addLayout(form)
        self.note = QLabel("只保存路径，不复制模型。Paraformer 需本地 FunASR 环境和 model.pt，Whisper 仅登记。")
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        save = PrimaryButton("添加模型", "plus")
        box.addWidget(save)

        def add():
            try:
                register(
                    file, self.engine.currentText(), self.name.text(), self.path.text()
                )
            except (OSError, ValueError) as exc:
                self.note.setText(str(exc))
                return
            self.accept()

        save.clicked.connect(add)

    def choose(self, single):
        path = (
            QFileDialog.getOpenFileName(self, "选择模型文件")[0]
            if single
            else QFileDialog.getExistingDirectory(self, "选择模型目录")
        )
        if path:
            self.path.setText(path)
