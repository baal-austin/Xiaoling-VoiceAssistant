"""Small editor for configured website, Android and Windows launchers."""
from PySide6.QtCore import QObject,Signal,QTimer,Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QListWidget,QLineEdit,QComboBox,QPushButton,QLabel,QInputDialog,QFileDialog
import threading,webbrowser


class PackageBridge(QObject):
    ready=Signal(list)


class LauncherDialog(QDialog):
    def __init__(self,service,parent=None):
        super().__init__(parent);self.service=service;self.items=service.items();self.setWindowTitle('启动管理');self.resize(680,600)
        self.setStyleSheet('QDialog{background:#f6f8fb} QListWidget,QLineEdit,QComboBox{background:white;border:1px solid #dce5f0;border-radius:6px;padding:5px} QPushButton{background:white;border:1px solid #dce5f0;border-radius:6px;padding:7px} QPushButton:hover{border-color:#245ca6}')
        layout=QVBoxLayout(self);layout.setContentsMargins(18,18,18,18);layout.setSpacing(10);self.list=QListWidget();self.list.setFocusPolicy(Qt.NoFocus);self.list.setMaximumHeight(240);layout.addWidget(self.list)
        self.kind=QComboBox()
        for label,value in [('请选择类型',None),('网站','website'),('安卓 APP','android'),('Windows 软件','windows'),('MuMu 模拟器','emulator')]:self.kind.addItem(label,value)
        self.name=QLineEdit();self.phrases=QLineEdit();self.close_phrases=QLineEdit();self.show_phrases=QLineEdit();self.maximize_phrases=QLineEdit();self.wake_hotkey=QLineEdit();self.value=QLineEdit()
        form=QFormLayout();self.form=form;layout.addLayout(form)
        self.value_label=QLabel('地址或动作')
        for field,hint in [(self.name,'例如：微信'),(self.phrases,'打开微信；启动微信'),(self.close_phrases,'关闭微信；退出微信'),(self.show_phrases,'显示微信；切到微信'),(self.maximize_phrases,'最大化木木'),(self.wake_hotkey,'例如：Ctrl+Alt+W'),(self.value,'选择类型后填写目标地址')]:field.setPlaceholderText(hint)
        for title,control in [('类型',self.kind),('名称',self.name),('打开语音词（分号分隔）',self.phrases),('关闭语音词（分号分隔）',self.close_phrases),('显示语音词',self.show_phrases),('最大化语音词',self.maximize_phrases),('软件唤醒快捷键',self.wake_hotkey)]:form.addRow(title,control)
        value_row=QHBoxLayout();value_row.addWidget(self.value);self.browse=QPushButton('选择目标');self.browse.clicked.connect(self.choose_target);value_row.addWidget(self.browse);form.addRow(self.value_label,value_row)
        self.kind.currentIndexChanged.connect(self.update_value_label)
        buttons=QHBoxLayout();layout.addLayout(buttons)
        for title,handler in [('添加',self.add),('保存修改',self.update),('删除',self.delete),('测试启动',self.test),('测试关闭',self.test_close)]:
            button=QPushButton(title);button.clicked.connect(handler);buttons.addWidget(button)
        self.message=QLabel('');layout.addWidget(self.message)
        self.list.currentRowChanged.connect(self.select)
        self.list.itemClicked.connect(self.toggle_selection)
        self._clicked_row=-1
        self.bridge=PackageBridge();self.bridge.ready.connect(self.show_packages)
        self.refresh();self.update_value_label();QTimer.singleShot(0,self._clear_initial_selection)

    def _clear_initial_selection(self):
        self.list.blockSignals(True);self.list.setCurrentRow(-1);self.list.clearSelection();self.list.blockSignals(False)
        self._clicked_row=-1;self.clear_form()

    def refresh(self):
        self.list.blockSignals(True)
        self.list.clear()
        labels={'website':'网站','browser':'网站','android':'安卓 APP','windows':'Windows 软件','emulator':'MuMu 模拟器'}
        for item in self.items:self.list.addItem(f"{item['name']}（{labels.get(item['type'],item['type'])}）")
        self.list.setCurrentRow(-1);self.list.clearSelection();self.list.blockSignals(False)
        self._clicked_row=-1
        self.clear_form()

    def clear_form(self):
        self.kind.setCurrentIndex(0)
        for field in (self.name,self.phrases,self.close_phrases,self.show_phrases,self.maximize_phrases,self.wake_hotkey,self.value):field.clear()

    def update_value_label(self):
        kind=self.kind.currentData()
        self.value_label.setText({None:'地址或动作','website':'网站 URL','browser':'浏览器动作','android':'APP 包名','windows':'EXE 文件路径','emulator':'模拟器动作'}.get(kind,'地址或动作'))
        self.browse.setText({'website':'选择网址','android':'选择 APP','windows':'选择 EXE'}.get(kind,'选择目标'))
        self.browse.setEnabled(kind in ('website','android','windows'))
        for field,visible in [(self.show_phrases,kind in ('windows','emulator')),(self.maximize_phrases,kind in ('windows','emulator')),(self.wake_hotkey,kind=='windows')]:
            field.setVisible(visible)
            label=self.form.labelForField(field)
            if label:label.setVisible(visible)

    def choose_target(self):
        kind=self.kind.currentData()
        if kind=='windows':self.choose_exe()
        elif kind=='android':self.choose_package()
        elif kind=='website':
            url,ok=QInputDialog.getText(self,'选择网址','输入完整网站地址',text=self.value.text() or 'https://')
            if ok:self.value.setText(url.strip())

    def choose_exe(self):
        path,_=QFileDialog.getOpenFileName(self,'选择 Windows 程序',self.value.text() or 'C:/','可执行文件 (*.exe)')
        if path:self.kind.setCurrentIndex(self.kind.findData('windows'));self.value.setText(path)

    def toggle_selection(self,item):
        row=self.list.row(item)
        if row==self._clicked_row:
            self.list.clearSelection();self.list.setCurrentRow(-1)
            self._clicked_row=-1;self.clear_form()
        else:
            self._clicked_row=row
            self.select(row)

    def select(self,index):
        if not 0<=index<len(self.items):
            self.clear_form();return
        item=self.items[index];self.kind.setCurrentIndex(self.kind.findData(item['type']));self.name.setText(item['name'])
        self.phrases.setText('；'.join(item['phrases']))
        self.close_phrases.setText('；'.join(item.get('close_phrases',[])))
        self.show_phrases.setText('；'.join(item.get('show_phrases',[])))
        self.maximize_phrases.setText('；'.join(item.get('maximize_phrases',[])))
        self.wake_hotkey.setText(item.get('wake_hotkey',''))
        self.value.setText(item.get('url') or item.get('package') or item.get('path') or item.get('action') or '')

    def data(self):
        kind=self.kind.currentData();item={'name':self.name.text().strip(),'type':kind,
              'phrases':[part.strip() for part in self.phrases.text().replace('；',';').split(';') if part.strip()],
              'close_phrases':[part.strip() for part in self.close_phrases.text().replace('；',';').split(';') if part.strip()]}
        item['show_phrases']=[part.strip() for part in self.show_phrases.text().replace('；',';').split(';') if part.strip()]
        item['maximize_phrases']=[part.strip() for part in self.maximize_phrases.text().replace('；',';').split(';') if part.strip()]
        if self.wake_hotkey.text().strip():item['wake_hotkey']=self.wake_hotkey.text().strip()
        if not kind:raise ValueError('请先选择类型')
        field={'website':'url','browser':'action','android':'package','windows':'path','emulator':'action'}[kind]
        item[field]=self.value.text().strip()
        return item

    def save(self):
        try:self.service.save(self.items);self.refresh();self.message.setText('已保存；重新开始监听后语法生效')
        except Exception as exc:self.message.setText(str(exc))

    def add(self):
        try:item=self.data()
        except ValueError as exc:self.message.setText(str(exc));return
        self.items.append(item);self.save()
    def update(self):
        index=self.list.currentRow()
        if index>=0:
            try:item=self.data()
            except ValueError as exc:self.message.setText(str(exc));return
            self.items[index]={**self.items[index],**item}
            if not self.wake_hotkey.text().strip():self.items[index].pop('wake_hotkey',None)
            self.save()
    def delete(self):
        index=self.list.currentRow()
        if index>=0:del self.items[index];self.save()
    def test(self):
        index=self.list.currentRow()
        if index>=0:self.message.setText(self.service.launch_async(self.items[index]))
    def test_close(self):
        index=self.list.currentRow()
        if index>=0:
            item=self.items[index]
            if item['type'] not in ('website','windows','android','emulator'):
                self.message.setText('此项不支持测试关闭');return
            action='stop' if item['type']=='emulator' else 'close'
            self.message.setText(self.service.launch_async({**item,'action':action}))
    def choose_package(self):
        self.message.setText('正在查询已安装 APP…')
        def work():
            try:packages=self.service.installed_packages()
            except Exception:packages=[]
            self.bridge.ready.emit(packages)
        threading.Thread(target=work,daemon=True).start()
    def show_packages(self,packages):
        if not packages:self.message.setText('ADB 未连接或没有第三方 APP');return
        selected,ok=QInputDialog.getItem(self,'已安装 APP','选择包名',packages,0,False)
        if ok:self.kind.setCurrentIndex(self.kind.findData('android'));self.value.setText(selected)
