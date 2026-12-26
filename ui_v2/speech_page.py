from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QDoubleSpinBox,
    QProgressBar,
    QCheckBox,
    QTableWidgetItem,
    QHeaderView,
    QAbstractSpinBox,
)
from .components import *


class SpeechPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("page")
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(16)
        page.addWidget(PageHeader("语音识别", "配置语音输入、唤醒与识别策略，测试识别效果并查看可用指令"))
        columns = QHBoxLayout()
        columns.setSpacing(16)
        device = Card()
        device.box.addWidget(SectionHeader("输入设备"))
        form = QFormLayout()
        form.setVerticalSpacing(14)
        microphone = QComboBox()
        microphone.setMinimumContentsLength(12)
        microphone.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        form.addRow("麦克风设备", microphone)

        def stepper(value, low, high, step):
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)
            spin = QDoubleSpinBox()
            spin.setRange(low, high)
            spin.setValue(value)
            spin.setSingleStep(step)
            spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
            layout.addWidget(spin, 1)
            for text, direction in [("−", -1), ("+", 1)]:
                button = SecondaryButton("", "minus" if direction < 0 else "plus")
                button.setFixedWidth(36)
                button.clicked.connect(
                    lambda checked=False, d=direction: spin.stepBy(d)
                )
                layout.addWidget(button)
            return row

        form.addRow("麦克风增益", stepper(1, 0.5, 8, 0.25))
        volume = QWidget()
        volume_box = QHBoxLayout(volume)
        volume_box.setContentsMargins(0, 0, 0, 0)
        meter = QProgressBar()
        meter.setRange(0, 100)
        meter.setValue(0)
        meter.setTextVisible(False)
        meter.setFixedHeight(10)
        volume_box.addWidget(meter)
        self.percent = QLabel("0%")
        volume_box.addWidget(self.percent)
        meter.valueChanged.connect(lambda v: self.percent.setText(f"{v}%"))
        form.addRow("实时麦克风音量", volume)
        device.box.addLayout(form)
        device.box.addStretch()
        columns.addWidget(device, 1)
        strategy = Card()
        strategy.box.addWidget(SectionHeader("识别策略"))
        form = QFormLayout()
        form.setVerticalSpacing(14)
        mode = QComboBox()
        mode.addItems(["快捷键", "唤醒词", "直接指令"])
        form.addRow("唤醒模式", mode)
        word = QLineEdit("小助手")
        form.addRow("唤醒词", word)
        form.addRow("置信度阈值", stepper(0.4, 0, 1, 0.05))
        strategy.box.addLayout(form)
        strategy.box.addWidget(QCheckBox("语音测试：只识别，不执行"))
        columns.addWidget(strategy, 1)
        page.addLayout(columns)
        test = Card()
        test.box.addWidget(SectionHeader("测试输入"))
        row = QHBoxLayout()
        form = QFormLayout()
        form.setVerticalSpacing(10)
        expected = QLineEdit()
        expected.setPlaceholderText("例如：小助手暂停")
        command = QLineEdit()
        command.setPlaceholderText("输入完整语音指令并按回车")
        form.addRow("测试期望指令", expected)
        form.addRow("手动指令", command)
        row.addLayout(form, 1)
        submit = PrimaryButton("提交", "play")
        submit.setMinimumSize(140, 48)
        row.addWidget(submit)
        test.box.addLayout(row)
        page.addWidget(test)
        commands = Card()
        heading = QHBoxLayout()
        heading.addWidget(SectionHeader("指令展示"))
        self.edit_video = SecondaryButton("编辑视频语音词", "pencil")
        self.personal=SecondaryButton("个人语音录入","mic")
        heading.addWidget(self.personal)
        heading.addWidget(self.edit_video)
        commands.box.addLayout(heading)
        table = DataTable(0, 3)
        table.setHorizontalHeaderLabels(["动作", "主命令", "同义词 / 别名（双击编辑）"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(DataTable.NoEditTriggers)
        table.setMinimumHeight(210)
        commands.box.addWidget(table)
        page.addWidget(commands)
        page.addStretch()
