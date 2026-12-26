from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel
from .components import *


class LaunchPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(20)
        page.addWidget(PageHeader("快捷启动", "管理常用网站、软件和应用的启动项，支持语音快速打开或关闭。"))
        tools = Card()
        row = QHBoxLayout()
        search = SearchBox()
        search.setPlaceholderText("搜索启动项（名称 / 类型 / 语音词）")
        search.addAction(icon("search"), QLineEdit.LeadingPosition)
        search.setMinimumHeight(36)
        row.addWidget(search, 1)
        row.addSpacing(20)
        self.add = PrimaryButton("添加启动项", "plus")
        row.addWidget(self.add)
        tools.box.addLayout(row)
        page.addWidget(tools)
        listing = Card()
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        for c, title in enumerate(("名称", "类型", "打开语音词", "关闭语音词", "操作")):
            label = QLabel(title)
            label.setObjectName("tableHeading")
            grid.addWidget(label, 0, c)

        self.grid = grid
        self.search = search
        self.rows = []
        self.add.clicked.connect(lambda: self.edit(None))
        grid.setColumnStretch(0, 2)
        grid.setColumnStretch(2, 2)
        grid.setColumnStretch(3, 2)
        listing.box.addLayout(grid)
        page.addWidget(listing)
        page.addStretch()
        search.textChanged.connect(self.filter_rows)

    def reload(self):
        for _, widgets in self.rows:
            for w in widgets:
                self.grid.removeWidget(w)
                w.hide()
                w.deleteLater()
        self.rows = []
        self.items = self.service.items()
        for index, item in enumerate(self.items):
            if item["type"] == "browser":
                continue
            kind, glyph = {
                "website": ("网站", "globe"),
                "windows": ("软件", "app-window"),
                "emulator": ("模拟器", "layers"),
                "android": ("安卓 APP", "smartphone"),
            }[item["type"]]
            name = QWidget()
            line = QHBoxLayout(name)
            line.setContentsMargins(0, 9, 0, 9)
            mark = QLabel()
            mark.setProperty("lucide", glyph)
            mark.setPixmap(icon(glyph).pixmap(24, 24))
            line.addWidget(mark)
            line.addWidget(QLabel(item["name"]))
            line.addStretch()
            actions = QWidget()
            buttons = QHBoxLayout(actions)
            buttons.setContentsMargins(0, 0, 0, 0)
            test = SecondaryButton("测试启动", "play")
            test.clicked.connect(lambda checked=False, obj=item: self.run(obj, "start"))
            edit = SecondaryButton("编辑", "pencil")
            edit.clicked.connect(lambda checked=False, i=index: self.edit(i))
            buttons.addWidget(test)
            buttons.addWidget(edit)
            category = QWidget()
            cat = QHBoxLayout(category)
            cat.setContentsMargins(0, 0, 0, 0)
            badge = QLabel()
            badge.setProperty(
                "lucide", "monitor" if item["type"] == "website" else "app-window"
            )
            badge.setPixmap(icon(badge.property("lucide")).pixmap(20, 20))
            cat.addWidget(badge)
            cat.addWidget(QLabel(kind))
            cat.addStretch()
            widgets = [name, category]
            for key in ("phrases", "close_phrases"):
                words = item.get(key, [])
                label = QLabel(next(iter(words), "—"))
                label.setToolTip("；".join(words))
                widgets.append(label)
            widgets.append(actions)
            for c, w in enumerate(widgets):
                self.grid.addWidget(w, len(self.rows) + 1, c)
            self.rows.append((kind + str(item), widgets))
        self.filter_rows(self.search.text())
        self.changed(self.items)

    def filter_rows(self, text):
        for key, widgets in self.rows:
            for widget in widgets:
                widget.setVisible(text.strip().casefold() in key.casefold())

    def edit(self, index):
        from .launcher_dialog import LauncherEditor
        from PySide6.QtWidgets import QMessageBox
        from core.parser import normalize

        dlg = LauncherEditor(self, None if index is None else self.items[index])
        dlg.service = self.service

        def execute(action):
            try:
                if action.startswith("测试"):
                    dlg.message.setText(
                        self.run(dlg.value(), "start" if action == "测试启动" else "close")
                    )
                    return
                items = self.items.copy()
                if self.service.items() != items:
                    raise ValueError("配置已变更，请重新打开编辑器")
                if action == "删除":
                    if (
                        QMessageBox.question(
                            dlg, "删除启动项", "确定删除 " + items[index]["name"] + "？"
                        )
                        != QMessageBox.Yes
                    ):
                        return
                    items.pop(index)
                else:
                    obj = dlg.value()
                    used = {
                        normalize(p)
                        for i, it in enumerate(items)
                        if i != index
                        for k in dlg.keys.values()
                        for p in it.get(k, [])
                    }
                    for k in dlg.keys.values():
                        phrases = {normalize(p) for p in obj.get(k, [])}
                        if used & phrases:
                            raise ValueError("语音词重复，请检查：" + next(iter(used & phrases)))
                        used.update(phrases)
                    if index is None:
                        items.append(obj)
                    else:
                        items[index] = obj
                self.service.save(items)
                dlg.accept()
                self.reload()
                self.saved()
            except Exception as exc:
                dlg.message.setText(str(exc))

        for title, button in dlg.buttons.items():
            button.clicked.connect(lambda checked=False, t=title: execute(t))
        if getattr(self, "editor", None):
            self.editor.deleteLater()
        self.editor = dlg
        dlg.setModal(True)
        dlg.show()
