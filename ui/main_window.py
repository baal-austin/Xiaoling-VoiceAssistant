from PySide6.QtCore import QObject,Signal,QTimer,Qt
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QGridLayout,QGroupBox,QScrollArea,QStackedWidget,QPushButton,QLabel,QComboBox,QSystemTrayIcon,QMenu,QLineEdit,QProgressBar,QDialog,QInputDialog,QCheckBox,QDoubleSpinBox,QTextBrowser,QAbstractSpinBox,QListWidget,QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView
from PySide6.QtGui import QIcon,QAction,QPixmap,QColor,QShortcut,QKeySequence,QPalette
from pathlib import Path
from urllib.parse import urlparse
import json,logging,threading,ctypes,time,queue
from core.speech import SpeechWorker
from core.parser import Command
class ScreenshotLabel(QLabel):
    def __init__(self,pixmap,callback):
        super().__init__();self.original=pixmap;self.callback=callback
        self.setPixmap(pixmap.scaledToWidth(min(600,pixmap.width())))
    def mousePressEvent(self,event):
        if self.pixmap():
            x=round(event.position().x()*self.original.width()/self.pixmap().width())
            y=round(event.position().y()*self.original.height()/self.pixmap().height())
            self.callback(x,y)
class Bridge(QObject):
    heard=Signal(object); error=Signal(str); level=Signal(int); recorded=Signal(str); launch_result=Signal(str); browser_diagnostic=Signal(object); emulator_status=Signal(str)
class MainWindow(QMainWindow):
    def __init__(self,settings,dispatcher):
        super().__init__(); self.settings=settings; self.dispatcher=dispatcher; self.worker=None
        self.control_queue=queue.Queue(maxsize=20)
        self.control_stop=threading.Event()
        self.control_thread=threading.Thread(target=self._control_loop,daemon=True)
        self.control_thread.start()
        self.setWindowTitle('小聆'); self.resize(900,720);self.setMinimumSize(760,600)
        icon_path=Path(__file__).resolve().parents[1]/'assets'/'xiaoling_256.png'
        self.setWindowIcon(QIcon(str(icon_path)))
        scroll=QScrollArea();scroll.setWidgetResizable(True);self.setCentralWidget(scroll)
        w=QWidget();w.setObjectName('assistantRoot');scroll.setWidget(w);l=QVBoxLayout(w);l.setSpacing(10);l.setContentsMargins(18,16,18,16)
        self.setStyleSheet('''QMainWindow,QScrollArea,QWidget#assistantRoot{background:#f4f7fb}
            QWidget{color:#17243a;font-size:13px} QLabel,QCheckBox{background:transparent}
            QGroupBox{background:white;border:1px solid #dce5f0;border-radius:10px;margin-top:10px;padding:12px;font-weight:600}
            QGroupBox::title{subcontrol-origin:margin;left:12px;padding:0 6px;color:#24446d}
            QPushButton{background:#e8f0fb;border:1px solid #c9d9ef;border-radius:7px;padding:7px 11px;min-height:22px}
            QPushButton:hover{background:#d9eaff} QPushButton:disabled{color:#9aa7b6;background:#f0f2f5}
            QLineEdit,QComboBox,QDoubleSpinBox{background:white;border:1px solid #ccd8e7;border-radius:6px;padding:5px;min-height:22px}
            QProgressBar{border:1px solid #ccd8e7;border-radius:5px;background:#edf3fa;text-align:center;min-height:15px}
            QProgressBar::chunk{background:#4d8be8;border-radius:4px}''')
        self.status=QLabel('监听已停止'); self.result=QLabel(''); self.target=QLabel('自动控制；可说“木木暂停”或“网页暂停”指定本次目标')
        self.microphone=QComboBox();self.microphone.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.microphone.setMinimumContentsLength(18);self.microphone.addItem('系统默认麦克风',None)
        try:
            import sounddevice as sd
            for i,device in enumerate(sd.query_devices()):
                if device['max_input_channels']>0:self.microphone.addItem(f'{i}: {device["name"]}',i)
        except Exception as exc:self.status.setText(str(exc))
        preferred=settings.get('microphone_name')
        if preferred:
            for index in range(1,self.microphone.count()):
                if self.microphone.itemText(index).split(': ',1)[-1]==preferred:
                    self.microphone.setCurrentIndex(index);break
        self.microphone.currentIndexChanged.connect(self.save_microphone)
        self.meter=QProgressBar();self.meter.setRange(0,100);self.meter.setFormat('%p%')
        self.wake_mode=QComboBox()
        for title,value in [('唤醒词','wake'),('直接指令','direct'),('快捷键','key')]:self.wake_mode.addItem(title,value)
        self.wake_mode.setCurrentIndex(max(0,self.wake_mode.findData(settings.get('wake_mode','wake'))))
        self.wake_mode.currentIndexChanged.connect(lambda:self.set_wake_mode(self.wake_mode.currentData()))
        self.gain=QDoubleSpinBox();self.gain.setRange(.5,8.0);self.gain.setSingleStep(.25);self.gain.setValue(settings.get('microphone_gain',1.0))
        self.gain.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.gain.valueChanged.connect(lambda value:(settings.__setitem__('microphone_gain',value),self.save_settings()))
        self.confidence=QDoubleSpinBox();self.confidence.setRange(0.0,1.0);self.confidence.setSingleStep(.05);self.confidence.setValue(settings.get('confidence',.55))
        self.confidence.setButtonSymbols(QAbstractSpinBox.NoButtons)
        def step_control(spin):
            box=QWidget();row=QHBoxLayout(box);row.setContentsMargins(0,0,0,0);row.setSpacing(4);row.addWidget(spin)
            for symbol,delta in [('－',-1),('＋',1)]:
                button=QPushButton(symbol);button.setFixedWidth(32);button.clicked.connect(lambda checked=False,d=delta,s=spin:s.stepBy(d));row.addWidget(button)
            return box
        gain_control=step_control(self.gain);confidence_control=step_control(self.confidence)
        self.confidence.valueChanged.connect(lambda value:(settings.__setitem__('confidence',value),self.save_settings()))
        self.test_mode=QCheckBox('语音测试：只识别，不执行');self.expected=QLineEdit();self.expected.setPlaceholderText('例如：小助手暂停')
        self.wake_word_input=QLineEdit(settings.get('wake_word','小助手'));self.wake_word_input.setPlaceholderText('例如：小聆');self.wake_word_input.editingFinished.connect(self.save_wake_word)
        self.details=QLabel('原文 / 纠正 / 置信度 / 指令：等待语音');self.stats=QLabel('测试次数 0；正确 0；匹配 0；误识别 0；误触发 0')
        self.test_counts={'total':0,'correct':0,'matched':0,'misrecognized':0,'false_trigger':0}
        self.key_shortcut=QShortcut(QKeySequence(settings.get('wake_key','Ctrl+Alt+V')),self);self.key_shortcut.activated.connect(self.on_hotkey)
        self.hotkey_started=False
        if settings.get('wake_mode')=='key':self.start_hotkey()
        self.input=QLineEdit();self.input.setPlaceholderText('输入完整语音指令并按回车');self.input.returnPressed.connect(lambda:(self.handle(self.input.text()),self.input.clear()))
        self.browser_status=QLabel('浏览器扩展：未连接')
        self.browser_details=QLabel('浏览器诊断：尚未运行')
        self.browser_details.setWordWrap(True)
        self.browser_trace=QLabel('浏览器指令：尚未发送')
        self.browser_trace.setWordWrap(True)
        self.browser_timer=QTimer(self)
        self.browser_timer.timeout.connect(self.update_browser_status)
        self.browser_timer.start(2000)
        self.button=QPushButton('开始监听'); self.button.clicked.connect(self.toggle)
        header_box=QWidget();header_box.setObjectName('hero');header=QGridLayout(header_box);header.setContentsMargins(15,10,15,10)
        logo=QLabel();logo.setPixmap(QPixmap(str(icon_path)).scaled(44,44,Qt.KeepAspectRatio,Qt.SmoothTransformation));header.addWidget(logo,0,0,2,1)
        title=QLabel('小聆');title.setObjectName('heroTitle');header.addWidget(title,0,1)
        self.status.setWordWrap(True);header.addWidget(self.status,0,2,Qt.AlignRight)
        self.target.setWordWrap(True);header.addWidget(self.target,1,1,1,2);header.setColumnStretch(1,1);l.addWidget(header_box)
        settings_box=QGroupBox('语音与输入');settings_grid=QGridLayout(settings_box);settings_grid.setHorizontalSpacing(12);settings_grid.setVerticalSpacing(7);l.addWidget(settings_box)
        fields=[('麦克风设备',self.microphone),('唤醒模式',self.wake_mode),('麦克风增益',gain_control),('置信度阈值',confidence_control),('测试期望指令',self.expected),('手动指令',self.input)]
        for index,(label,control) in enumerate(fields):
            row,column=divmod(index,2);settings_grid.addWidget(QLabel(label),row,column*2);settings_grid.addWidget(control,row,column*2+1)
        settings_grid.addWidget(QLabel('麦克风音量'),3,0);settings_grid.addWidget(self.meter,3,1)
        settings_grid.addWidget(self.test_mode,3,2,1,2)
        settings_grid.addWidget(QLabel('唤醒词'),4,0);settings_grid.addWidget(self.wake_word_input,4,1)
        settings_grid.setColumnStretch(1,1);settings_grid.setColumnStretch(3,1)
        self.details.setWordWrap(True);self.result.setWordWrap(True)
        self.result.setMinimumHeight(28);self.result.setStyleSheet('background:#eef6ff;border-radius:6px;padding:6px;color:#174878;font-weight:600')
        self.browser_status.setStyleSheet('color:#245483;font-weight:600')
        state_box=QGroupBox('运行状态与识别结果');state_grid=QGridLayout(state_box);l.addWidget(state_box)
        for row,(label,control) in enumerate([('识别详情',self.details),('执行结果',self.result),('测试统计',self.stats),('扩展连接',self.browser_status),('网页诊断',self.browser_details),('指令回执',self.browser_trace)]):
            state_grid.addWidget(QLabel(label),row,0,Qt.AlignTop);state_grid.addWidget(control,row,1)
        state_grid.setColumnStretch(1,1)
        controls_box=QGroupBox('手动控制');controls_layout=QVBoxLayout(controls_box);l.addWidget(controls_box)
        choose_row=QHBoxLayout();choose_row.addWidget(QLabel('控制对象'));self.control_target=QComboBox();self.control_target.addItem('自动选择',('auto',None));self.control_target.addItem('浏览器视频',('browser',None));self.control_target.addItem('MuMu 模拟器',('emulator',None))
        configured=[]
        if self.dispatcher.launchers:
            try:configured=self.dispatcher.launchers.items()
            except Exception:logging.exception('Failed to load control targets')
        if isinstance(configured,list):
            for item in configured:
                if item.get('type') in ('windows','android'):self.control_target.addItem(item['name'],('phoenix' if item.get('package')=='com.phoenix.read' else 'software',item))
        choose_row.addWidget(self.control_target);choose_row.addStretch();controls_layout.addLayout(choose_row)
        self.control_help=QLabel('控制当前浏览器视频。播放/暂停先读取真实播放状态。');self.control_help.setWordWrap(True);controls_layout.addWidget(self.control_help)
        self.control_stack=QStackedWidget();controls_layout.addWidget(self.control_stack)
        browser_page=QWidget();browser_grid=QGridLayout(browser_page);self.control_stack.addWidget(browser_page)
        self.browser_buttons=[]
        browser_actions=[('播放 / 暂停','toggle','先检测播放状态，再播放或暂停'),('下一集','next','切换到网站的下一集'),('上一集','previous','切换到网站的上一集'),('快进 5 秒','forward','视频进度向前 5 秒'),('快退 5 秒','backward','视频进度向后 5 秒'),('全屏','fullscreen','将视频铺满屏幕'),('退出全屏','exit_fullscreen','恢复普通窗口'),('诊断视频','diagnose','查看当前标签及视频状态')]
        for index,(title,action,help_text) in enumerate(browser_actions):
            button=QPushButton(title);button.setToolTip(help_text)
            if action=='diagnose':button.clicked.connect(lambda:self._enqueue_control('browser_diagnose','当前标签'))
            else:button.clicked.connect(lambda checked=False,a=action:self.manual_browser(a))
            browser_grid.addWidget(button,index//5,index%5);self.browser_buttons.append(button)
        emulator_page=QWidget();emulator_grid=QGridLayout(emulator_page);self.control_stack.addWidget(emulator_page)
        for index,(title,action) in enumerate([('启动 MuMu','start'),('关闭 MuMu','stop')]):
            button=QPushButton(title);button.clicked.connect(lambda checked=False,a=action:self.control_mumu(a));emulator_grid.addWidget(button,0,index)
        for index,(title,maximize) in enumerate([('显示在前台',False),('窗口最大化',True)],start=2):
            button=QPushButton(title);button.clicked.connect(lambda checked=False,m=maximize:self._enqueue_control('window_emulator',m));emulator_grid.addWidget(button,0,index)
        phoenix_page=QWidget();phoenix_grid=QGridLayout(phoenix_page);self.control_stack.addWidget(phoenix_page)
        self.manual_buttons=[]
        for index,(label,action,help_text) in enumerate([('播放 / 暂停','play','点击画面中心切换状态，不推断当前状态'),('下一集','next','向上滑动一次'),('上一集','previous','向下滑动一次')]):
            test=QPushButton(label);test.setToolTip(help_text);test.clicked.connect(lambda checked=False,a=action:self.manual_emulator(a));phoenix_grid.addWidget(test,1,index);self.manual_buttons.append(test)
        calibrate=QPushButton('校准按钮');calibrate.setToolTip('截取 MuMu 画面并保存当前 APP 的按钮位置');calibrate.clicked.connect(self.calibrate);phoenix_grid.addWidget(calibrate,1,3)
        for index,(title,action) in enumerate([('启动红果短剧','start'),('关闭红果短剧','close')]):
            button=QPushButton(title);button.clicked.connect(lambda checked=False,a=action:self.control_configured_software(a));phoenix_grid.addWidget(button,0,index)
        software_page=QWidget();software_grid=QGridLayout(software_page);self.control_stack.addWidget(software_page)
        self.software_buttons=[]
        for index,(title,action,help_text) in enumerate([('启动软件','start','启动所选配置的软件或安卓 APP'),('关闭软件','close','关闭所选配置的软件或安卓 APP')]):
            button=QPushButton(title);button.setToolTip(help_text);button.clicked.connect(lambda checked=False,a=action:self.control_configured_software(a));software_grid.addWidget(button,0,index);self.software_buttons.append(button)
        for index,(title,maximize) in enumerate([('显示在前台',False),('窗口最大化',True)],start=2):
            button=QPushButton(title);button.clicked.connect(lambda checked=False,m=maximize:self.show_configured_window(m));software_grid.addWidget(button,0,index);self.software_buttons.append(button)
        preferred_target=settings.get('selected_control_target','auto')
        if preferred_target in ('browser','emulator'):
            self.control_target.setCurrentIndex(1 if preferred_target=='browser' else 2)
        self.switch_control_target(persist=False)
        self.control_target.currentIndexChanged.connect(self.switch_control_target)
        self.test_mode.toggled.connect(lambda checked:[button.setEnabled(not checked) for button in self.manual_buttons+self.browser_buttons+self.software_buttons])
        tools_box=QGroupBox('工具与配置');tools_grid=QGridLayout(tools_box);l.addWidget(tools_box)
        for index,(title,callback,help_text) in enumerate([('开始 / 停止监听',self.toggle,'启动或停止麦克风语音识别'),('录音 5 秒',self.record_test,'录制麦克风样本以检查音质'),('回放录音',self.play_recording,'播放最近一次录音'),('环境诊断',self.diagnose,'查看模型、ADB 与 MuMu 状态'),('启动管理',self.edit_launchers,'配置网站、安卓 APP 和 Windows 软件')]):
            button=self.button if index==0 else QPushButton(title);button.setToolTip(help_text)
            if index:button.clicked.connect(callback)
            tools_grid.addWidget(button,index//5,index%5)
        copy_token=QPushButton('复制令牌');copy_token.setToolTip('复制本地浏览器扩展认证令牌');copy_token.clicked.connect(lambda:QApplication.clipboard().setText(self.dispatcher.browser.token));tools_grid.addWidget(copy_token,1,0)
        install_extension=QPushButton('安装浏览器插件');install_extension.clicked.connect(self.install_browser_extension);tools_grid.addWidget(install_extension,1,4)
        help_button=QPushButton('功能介绍');help_button.clicked.connect(self.show_feature_help);tools_grid.addWidget(help_button,1,1)
        self.autostart=QCheckBox('开机自动启动');self.autostart.setChecked(settings.get('autostart',False));self.autostart.toggled.connect(self.set_autostart);tools_grid.addWidget(self.autostart,1,3,1,2)
        l.addStretch()
        self.bridge=Bridge(); self.bridge.heard.connect(self.on_recognition); self.bridge.error.connect(self.fail);self.bridge.level.connect(self.meter.setValue);self.bridge.recorded.connect(self.recorded);self.bridge.launch_result.connect(self.result.setText);self.bridge.browser_diagnostic.connect(self.show_browser_diagnostic)
        self.bridge.emulator_status.connect(self._set_emulator_status);self._emulator_status='检测中';self._emulator_checking=False
        if self.dispatcher.launchers:self.dispatcher.launchers.notify=self.bridge.launch_result.emit
        self.tray=QSystemTrayIcon(self);self.tray.setIcon(QIcon(str(icon_path))); menu=QMenu(); show=QAction('显示',self); show.triggered.connect(self.showNormal); quit_action=QAction('退出',self); quit_action.triggered.connect(self.quit)
        menu.addAction(show);menu.addAction(quit_action);self.tray.setContextMenu(menu);self.tray.show()
        self._build_navigation(scroll,l,header_box,settings_box,state_box,controls_box,tools_box)

    def _build_navigation(self,old_scroll,old_layout,header_box,settings_box,state_box,controls_box,tools_box):
        for widget in (header_box,settings_box,state_box,controls_box,tools_box):old_layout.removeWidget(widget)
        old_scroll.takeWidget()
        shell=QWidget();shell.setObjectName('shell');root=QHBoxLayout(shell);root.setContentsMargins(0,0,0,0);root.setSpacing(0)
        side=QWidget();side.setObjectName('sidebar');side.setFixedWidth(180);side_layout=QVBoxLayout(side);side_layout.setContentsMargins(12,24,12,16);side_layout.setSpacing(16)
        brand=QLabel('小聆\n语音控制你的电脑');brand.setObjectName('brand');side_layout.addWidget(brand)
        self.navigation=QListWidget();self.navigation.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff);self.navigation.setFixedHeight(430);self.navigation.addItems(['首页概览','语音识别','手动控制','快捷启动','指令管理','运行日志','系统设置']);side_layout.addWidget(self.navigation);side_layout.addStretch()
        root.addWidget(side)
        self.pages=QStackedWidget();root.addWidget(self.pages,1)
        def page(title):
            area=QScrollArea();area.setWidgetResizable(True);body=QWidget();body.setObjectName('page');layout=QVBoxLayout(body);layout.setContentsMargins(24,24,24,24);layout.setSpacing(16)
            heading=QLabel(title);heading.setObjectName('pageTitle');layout.addWidget(heading)
            descriptions={'首页概览':'实时语音控制 · 快捷操作应用 · 状态一目了然','语音识别':'配置语音输入、唤醒与识别策略，测试识别效果','手动控制':'选择控制对象，直接操作视频与应用窗口','快捷启动':'管理常用网站、软件和应用的快捷启动语音指令','指令管理':'查看可用动作、主命令与同义词','运行日志':'查看应用运行日志、诊断信息与指令历史记录','系统设置':'配置识别引擎、主题外观、工具与系统行为'}
            description=QLabel(descriptions.get(title,''));description.setObjectName('description');layout.addWidget(description);area.setWidget(body);self.pages.addWidget(area);return layout
        home=page('首页概览');home.addWidget(header_box)
        status_cards=QWidget();card_grid=QGridLayout(status_cards);card_grid.setContentsMargins(0,0,0,0);card_grid.setSpacing(12)
        self.home_mic=QLabel('系统默认麦克风');self.home_browser=QLabel('检测中');self.home_mumu=QLabel('检测中');self.home_model=QLabel('Vosk / CPU')
        for column,(title,value) in enumerate([('麦克风',self.home_mic),('浏览器扩展',self.home_browser),('MuMu',self.home_mumu),('识别引擎',self.home_model)]):
            card=QGroupBox(title);card.setMinimumHeight(88);card_layout=QVBoxLayout(card);value.setObjectName('cardValue');card_layout.addWidget(value);card_grid.addWidget(card,0,column)
        home.addWidget(status_cards)
        home.addWidget(QLabel('实时麦克风音量'));self.home_meter=QProgressBar();self.home_meter.setRange(0,100);self.home_meter.setFormat('%p%');home.addWidget(self.home_meter);self.bridge.level.connect(self.home_meter.setValue)
        home.addWidget(state_box);home.addWidget(self.button);home.addStretch()
        recognition=QGroupBox('识别结果');recognition_layout=QFormLayout(recognition)
        self.raw_display=QLabel('等待语音输入');self.corrected_display=QLabel('—');self.command_display=QLabel('—')
        for label,value in [('原始识别文本',self.raw_display),('纠正文本',self.corrected_display),('最终匹配指令',self.command_display),('执行结果',self.result)]:
            value.setWordWrap(True);recognition_layout.addRow(label,value)
        home.removeWidget(state_box);home.insertWidget(home.count()-2,recognition)
        state_box.setTitle('诊断信息');home.insertWidget(home.count()-1,state_box)
        self.bridge.heard.connect(self._update_recognition_display)
        voice=page('语音识别');voice.addWidget(settings_box);voice.addStretch()
        grid=settings_box.layout()
        input_card=QGroupBox('输入设备');input_form=QFormLayout(input_card)
        strategy_card=QGroupBox('识别策略');strategy_form=QFormLayout(strategy_card)
        test_card=QGroupBox('测试输入');test_form=QFormLayout(test_card)
        for widget in (self.microphone,self.wake_mode,self.gain.parentWidget(),self.confidence.parentWidget(),self.expected,self.input,self.meter,self.test_mode,self.wake_word_input):grid.removeWidget(widget)
        input_form.addRow('麦克风设备',self.microphone);input_form.addRow('麦克风增益',self.gain.parentWidget());input_form.addRow('实时麦克风音量',self.meter)
        strategy_form.addRow('唤醒模式',self.wake_mode);strategy_form.addRow('唤醒词',self.wake_word_input);strategy_form.addRow('置信度阈值',self.confidence.parentWidget());strategy_form.addRow(self.test_mode)
        test_form.addRow('测试期望指令',self.expected);test_form.addRow('手动指令',self.input)
        voice.removeWidget(settings_box);settings_box.hide();two_columns=QHBoxLayout();two_columns.addWidget(input_card);two_columns.addWidget(strategy_card);voice.insertLayout(2,two_columns);voice.insertWidget(3,test_card)
        control=page('手动控制');control.addWidget(controls_box);control.addStretch()
        browser_grid=self.control_stack.widget(0).layout()
        sections=QGridLayout()
        for row,column,title,indices in [(0,0,'播放控制',[0,1,2]),(0,1,'进度控制',[3,4]),(1,0,'显示控制',[5,6]),(1,1,'诊断',[7])]:
            card=QGroupBox(title);buttons=QHBoxLayout(card)
            for index in indices:
                button=self.browser_buttons[index];browser_grid.removeWidget(button);button.setMinimumHeight(62);buttons.addWidget(button)
            sections.addWidget(card,row,column)
        browser_grid.addLayout(sections,0,0,1,5)
        launch=page('快捷启动');launch_tools=QHBoxLayout();self.launch_search=QLineEdit();self.launch_search.setPlaceholderText('搜索名称、类型或语音词');self.launch_search.textChanged.connect(self.refresh_launch_table);launch_tools.addWidget(self.launch_search)
        launch_button=QPushButton('管理启动项');launch_button.clicked.connect(self.edit_launchers);launch_tools.addWidget(launch_button);launch.addLayout(launch_tools)
        self.launch_table=QTableWidget(0,4);self.launch_table.setHorizontalHeaderLabels(['名称','类型','打开语音词','关闭语音词']);self.launch_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);self.launch_table.setEditTriggers(QTableWidget.NoEditTriggers);launch.addWidget(self.launch_table)
        self.refresh_launch_table()
        commands=page('指令管理');command_table=QTableWidget(0,3);command_table.setHorizontalHeaderLabels(['动作','主命令','同义词 / 别名']);command_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);command_table.setEditTriggers(QTableWidget.NoEditTriggers)
        aliases=self.dispatcher.aliases if isinstance(self.dispatcher.aliases,dict) else {};command_table.setRowCount(len(aliases))
        for row,(action,words) in enumerate(aliases.items()):
            for column,value in enumerate((action,words[0] if words else '', '；'.join(words[1:]))):command_table.setItem(row,column,QTableWidgetItem(value))
        commands.addWidget(command_table)
        logs=page('运行日志');self.log_view=QTextBrowser();logs.addWidget(self.log_view)
        log_tools=QHBoxLayout();self.log_search=QLineEdit();self.log_search.setPlaceholderText('搜索日志内容（如：启动、错误、命令）');self.log_search.textChanged.connect(self.refresh_logs);log_tools.addWidget(self.log_search)
        self.log_errors=QCheckBox('仅显示错误');self.log_errors.toggled.connect(self.refresh_logs);log_tools.addWidget(self.log_errors)
        refresh=QPushButton('刷新');refresh.clicked.connect(self.refresh_logs);log_tools.addWidget(refresh)
        copy_log=QPushButton('复制');copy_log.clicked.connect(lambda:QApplication.clipboard().setText(self.log_view.toPlainText()));log_tools.addWidget(copy_log);logs.insertLayout(2,log_tools)
        system=page('系统设置')
        appearance=QGroupBox('外观');appearance_layout=QFormLayout(appearance);system.addWidget(appearance)
        self.theme_choice=QComboBox();self.theme_choice.addItems(['跟随系统','浅色','深色']);self.theme_choice.setCurrentIndex({'system':0,'light':1,'dark':2}.get(self.settings.get('theme','system'),0));self.theme_choice.currentIndexChanged.connect(self.apply_theme);appearance_layout.addRow('主题模式',self.theme_choice)
        engine_card=QGroupBox('识别引擎');engine_layout=QFormLayout(engine_card);system.addWidget(engine_card)
        self.model_status=QLabel('Vosk · 本地 CPU');engine_layout.addRow('当前模型 / 设备',self.model_status)
        self.model_choice=QComboBox();engine_layout.addRow('本地识别模型',self.model_choice);self.model_choice.activated.connect(self.select_model)
        model_button=QPushButton('管理本地识别模型');model_button.clicked.connect(self.manage_models);engine_layout.addRow(model_button)
        system.addWidget(tools_box);system.addStretch()
        for button in tools_box.findChildren(QPushButton):
            if button.text()=='启动管理':button.hide()
        self.theme_buttons=[];theme_row=QHBoxLayout()
        for index,title in enumerate(('跟随系统','浅色','深色')):
            button=QPushButton(title);button.setCheckable(True);button.setChecked(index==self.theme_choice.currentIndex());button.clicked.connect(lambda checked=False,i=index:self.theme_choice.setCurrentIndex(i));theme_row.addWidget(button);self.theme_buttons.append(button)
        appearance_layout.takeRow(self.theme_choice);self.theme_choice.hide();appearance_layout.addRow('主题模式',theme_row)
        self.setCentralWidget(shell);self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex);self.navigation.currentRowChanged.connect(lambda i:self.refresh_logs() if i==5 else None);self.navigation.setCurrentRow(0)
        self.refresh_models();self.browser_timer.timeout.connect(self.refresh_home_runtime);self.refresh_home_runtime()
        self.apply_theme(self.theme_choice.currentIndex(),persist=False)

    def _update_recognition_display(self,item):
        if isinstance(item,dict):
            self.raw_display.setText(item.get('raw',''));self.corrected_display.setText(item.get('corrected',''))
            command=self.dispatcher.match_only(item.get('corrected',''));self.command_display.setText(command.action if command else '未匹配')

    def refresh_home_runtime(self):
        heartbeat=self.dispatcher.browser.last_heartbeat
        browser='已连接' if isinstance(heartbeat,(int,float)) and time.monotonic()-heartbeat<5 else '未连接'
        self.home_browser.setText(browser);self.home_mumu.setText(self._emulator_status)
        self.home_mic.setText(self.microphone.currentText().split(': ',1)[-1]);self.home_model.setText('Vosk / CPU')
        if self._emulator_checking:return
        self._emulator_checking=True
        def check():
            try:
                devices=self.dispatcher.emulator.devices()
                serial=self.settings.get('adb_serial')
                status='已连接' if serial in devices else '未连接'
            except Exception:status='检测失败'
            self.bridge.emulator_status.emit(status)
        threading.Thread(target=check,daemon=True).start()

    def _set_emulator_status(self,status):
        self._emulator_status=status;self._emulator_checking=False
        if hasattr(self,'home_mumu'):self.home_mumu.setText(status)

    def apply_theme(self,index,persist=True):
        dark=index==2 or (index==0 and QApplication.palette().color(QPalette.Window).lightness()<128)
        for i,button in enumerate(getattr(self,'theme_buttons',[])):button.setChecked(i==index)
        from ui.icons import icon
        for i,name in enumerate(('home','mic','control','launch','log','log','settings')):self.navigation.item(i).setIcon(icon(name,'#dddddd' if dark else '#444444'))
        if persist and hasattr(self,'theme_choice'):
            self.settings['theme']=('system','light','dark')[index];self.save_settings()
        bg='#151a23' if dark else '#fafafa';surface='#202938' if dark else '#ffffff';ink='#edf3fc' if dark else '#202020';edge='#354153' if dark else '#dedede';accent='#78aaff' if dark else '#075aab'
        self.result.setStyleSheet(f'background:{edge};color:{ink};border-radius:6px;padding:6px;font-weight:600')
        self.setStyleSheet(f'''QWidget#shell,QWidget#page,QScrollArea{{background:{bg};color:{ink}}} QWidget#sidebar{{background:{surface};border-right:1px solid {edge}}}
            QWidget#hero{{background:{surface};border-radius:12px}} QLabel#heroTitle{{font-size:21px;font-weight:700;color:{accent}}}
            QLabel#cardValue{{font-size:17px;font-weight:600;color:{ink}}}
            QWidget{{font-family:'Microsoft YaHei UI';font-size:14px}} QLabel#brand{{font-size:18px;font-weight:600;color:{ink}}} QLabel#pageTitle{{font-size:26px;font-weight:700;color:{ink}}} QLabel#description{{color:#808080;font-size:12px;margin-bottom:12px}}
            QLabel,QCheckBox{{color:{ink};background:transparent}} QGroupBox{{background:{surface};color:{ink};border:1px solid {edge};border-radius:10px;margin-top:10px;padding:12px}}
            QGroupBox::title{{subcontrol-origin:margin;left:12px;padding:0 6px}} QListWidget{{background:transparent;border:0;color:{ink};font-size:14px}}
            QListWidget::item{{padding:11px;border-radius:7px}} QListWidget::item:selected{{background:{edge};color:{accent}}}
            QPushButton{{background:{surface};color:{ink};border:1px solid {edge};border-radius:7px;padding:7px 11px;min-height:23px}}
            QPushButton:hover{{border-color:{accent}}} QPushButton:checked{{background:{edge};color:{accent}}} QPushButton:disabled{{color:#8793a4}}
            QLineEdit,QComboBox,QDoubleSpinBox,QTextBrowser{{background:{surface};color:{ink};border:1px solid {edge};border-radius:6px;padding:5px;min-height:22px}}
            QProgressBar{{border:1px solid {edge};border-radius:5px;background:{surface};color:{ink};text-align:center}} QProgressBar::chunk{{background:{accent}}}''')
        for table in self.findChildren(QTableWidget):
            table.setShowGrid(False);table.setAlternatingRowColors(True);table.verticalHeader().hide();table.verticalHeader().setDefaultSectionSize(48)
            table.setStyleSheet(f'QTableWidget{{background:{surface};color:{ink};border:1px solid {edge};border-radius:10px;alternate-background-color:{bg}}} QHeaderView::section{{background:{edge};color:{ink};padding:12px;border:0;font-weight:600}}')

    def refresh_logs(self):
        path=Path(__file__).resolve().parents[1]/'logs'/'assistant.log'
        if path.exists():
            lines=path.read_text(encoding='utf-8',errors='replace')[-12000:].splitlines();needle=self.log_search.text().casefold() if hasattr(self,'log_search') else ''
            lines=[line for line in lines if needle in line.casefold() and (not hasattr(self,'log_errors') or not self.log_errors.isChecked() or 'ERROR' in line or 'CRITICAL' in line)]
            self.log_view.setPlainText('\n'.join(lines))

    def refresh_launch_table(self):
        if not hasattr(self,'launch_table'):return
        items=self.dispatcher.launchers.items() if self.dispatcher.launchers else []
        if not isinstance(items,list):items=[]
        needle=self.launch_search.text().casefold()
        matches=[item for item in items if needle in ' '.join([item.get('name',''),item.get('type','')]+item.get('phrases',[])+item.get('close_phrases',[])).casefold()]
        labels={'website':'网站','android':'安卓 APP','windows':'Windows 软件','emulator':'MuMu','browser':'浏览器'}
        self.launch_table.setRowCount(len(matches))
        for row,item in enumerate(matches):
            for column,value in enumerate((item.get('name',''),labels.get(item.get('type'),item.get('type','')),'；'.join(item.get('phrases',[])),'；'.join(item.get('close_phrases',[])))):
                self.launch_table.setItem(row,column,QTableWidgetItem(value))

    def manage_models(self):
        path=Path(__file__).resolve().parents[1]/'config'/'models.json'
        records=json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
        name,ok=QInputDialog.getText(self,'添加本地模型','模型名称（取消可查看已有模型）')
        if ok and name.strip():
            engine,chosen=QInputDialog.getItem(self,'识别引擎','引擎',['Vosk','Paraformer','Whisper'],0,False)
            if chosen:
                folder=QFileDialog.getOpenFileName(self,'选择 Whisper 模型文件')[0] if engine=='Whisper' else QFileDialog.getExistingDirectory(self,'选择模型目录')
                if folder:
                    records.append({'name':name.strip(),'engine':engine,'path':folder});path.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
        summary='\n'.join(f"{r['name']} · {r['engine']} · {'可用' if r['engine']=='Vosk' else '已登记，运行适配待实现'}" for r in records)
        self.model_status.setText('当前引擎：Vosk · CPU\n'+(summary or '尚无额外模型'));self.refresh_models()

    def refresh_models(self):
        path=Path(__file__).resolve().parents[1]/'config'/'models.json'
        records=json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
        self.model_choice.clear();self.model_choice.addItem('Vosk 中文小模型（当前可用）',('Vosk',self.settings.get('model_path','models/vosk-model-small-cn-0.22')))
        for record in records:self.model_choice.addItem(f"{record['name']} · {record['engine']}{'' if record['engine']=='Vosk' else '（运行适配待实现）'}",(record['engine'],record['path']))

    def select_model(self,index):
        engine,path=self.model_choice.itemData(index)
        if engine!='Vosk':self.result.setText(f'{engine} 模型已登记，实时识别适配尚未实现');self.model_choice.setCurrentIndex(0);return
        model_path=Path(path);model_path=model_path if model_path.is_absolute() else Path(__file__).resolve().parents[1]/model_path
        if not model_path.exists():self.result.setText('模型目录不存在');self.model_choice.setCurrentIndex(0);return
        self.settings['model_path']=path;self.save_settings();self.result.setText('Vosk 模型已选择，重新开始监听后生效')
    def update_browser_status(self):
        browser=self.dispatcher.browser
        if time.monotonic()-browser.last_heartbeat<5:message='浏览器扩展：已连接'
        elif time.time()-browser.last_auth_failure<60:message='浏览器扩展：认证失败，请在扩展选项中更新令牌'
        else:message='浏览器扩展：未连接（网页视频需要扩展）'
        self.browser_status.setText(message)
        command=browser.last_command or {}
        result=browser.last_result or {}
        self.browser_trace.setText('浏览器指令：{action} | JavaScript 回执：{reply}'.format(
            action=command.get('action','尚未发送'),reply=result.get('message','尚未收到')))
    def toggle(self):
        if self.worker:
            self.worker.stop();self.worker=None;self.status.setText('监听已停止');self.button.setText('开始监听');return
        launch_items=self.dispatcher.launchers.items() if self.dispatcher.launchers else []
        self.worker=SpeechWorker(self.settings['model_path'],self.microphone.currentData(),self.bridge.heard.emit,self.bridge.error.emit,self.bridge.level.emit,self.settings.get('confidence',.55),self.dispatcher.aliases,self.settings['wake_word'],self.settings.get('microphone_gain',1.0),self.settings.get('homophones',{}),launch_items)
        self.worker.start();self.status.setText('正在监听');self.button.setText('停止监听')
    def handle(self,text):
        if self.test_mode.isChecked():self.result.setText('测试模式：未执行控制');return
        self.status.setText('识别：'+text)
        self._enqueue_control('command',text)
    def _enqueue_control(self,kind,value):
        try:
            self.control_queue.put_nowait((kind,value))
            self.result.setText('正在执行：'+str(value))
        except queue.Full:
            self.result.setText('控制任务过多，请稍后重试')
            logging.warning('Control queue full; ignored %s %s',kind,value)
    def _control_loop(self):
        while not self.control_stop.is_set():
            try:kind,value=self.control_queue.get(timeout=.2)
            except queue.Empty:continue
            if kind is None:break
            try:
                if kind=='command':result=self.dispatcher.dispatch(value)
                elif kind=='browser_toggle':
                    data=self.dispatcher.browser.diagnose()
                    self.bridge.browser_diagnostic.emit(data)
                    details=data.get('details') or {}
                    if not data.get('handled',data.get('ok',False)) or not details.get('videoCount'):
                        result=data.get('message','未找到当前网页视频')
                    else:
                        action='pause' if details.get('playing') else 'play'
                        result=self.dispatcher.browser.execute(Command(action,target='browser'))
                elif kind=='browser':result=self.dispatcher.browser.execute(Command(value,target='browser'))
                elif kind=='browser_diagnose':
                    data=self.dispatcher.browser.diagnose()
                    self.bridge.browser_diagnostic.emit(data)
                    result=data.get('message','浏览器诊断完成')
                elif kind in ('window_emulator','window_software'):
                    from core.windows_process import show_window
                    result=show_window(path=(value[1] if isinstance(value,tuple) else value) if kind=='window_software' else None,
                                       emulator=kind=='window_emulator',maximize=value is True or isinstance(value,tuple))
                else:result=self.dispatcher.emulator.execute(Command(value))
                if kind=='command':logging.info('input=%s result=%s',value,result)
                else:logging.info('manual %s action=%s result=%s',kind,value,result)
            except Exception as exc:
                result='执行失败：'+str(exc)
                logging.exception('Control command failed: %s %s',kind,value)
            self.bridge.launch_result.emit(result)
            self.control_queue.task_done()
    def on_recognition(self,item):
        if isinstance(item,str):item={'raw':item,'corrected':item,'confidence':1.0,'latency_ms':0,'accepted':True}
        command=self.dispatcher.match_only(item['corrected'])
        launch=self.dispatcher.launchers.match(item['corrected'].removeprefix(self.settings['wake_word'])) if self.dispatcher.launchers else None
        action=command.action if command else (f"{'关闭' if launch.get('action') in ('close','stop') else '启动'} {launch['name']}" if launch else '未匹配')
        self.details.setText(f"原文：{item['raw']}　　纠正：{item['corrected']}\n置信度：{item['confidence']:.2f}　　匹配指令：{action}　　延迟：{item['latency_ms']} 毫秒")
        logging.info('speech raw=%r corrected=%r confidence=%.3f action=%s accepted=%s',item['raw'],item['corrected'],item['confidence'],action,item['accepted'])
        if self.test_mode.isChecked():
            counts=self.test_counts;counts['total']+=1
            expected=self.expected.text().strip()
            if expected and item['corrected']==expected:counts['correct']+=1
            elif expected:counts['misrecognized']+=1
            if command:counts['matched']+=1
            if not expected and command:counts['false_trigger']+=1
            self.stats.setText(f"测试次数 {counts['total']}；正确 {counts['correct']}；匹配 {counts['matched']}；误识别 {counts['misrecognized']}；误触发 {counts['false_trigger']}")
            return
        if not item['accepted']:
            self.result.setText('置信度低，未执行');return
        if command and command.action in ('shutdown','restart','lock') and item['confidence']<self.settings.get('system_confidence',.85):
            self.result.setText('系统指令置信度不足，未执行');return
        if command and self.settings.get('wake_mode','wake')=='wake' and not item['corrected'].startswith(self.settings['wake_word']) and time.monotonic()>=self.dispatcher.awake_until:
            self.result.setText('已识别指令，但缺少唤醒词；未执行');return
        self.handle(item['corrected'])
    def record_test(self):
        if self.worker:self.result.setText('请先停止监听再录音');return
        from core.speech import record_sample
        path=Path(__file__).resolve().parents[1]/'logs'/'microphone_test.wav'
        device=self.microphone.currentData();gain=self.gain.value()
        def work():
            try:record_sample(path,device,5,gain);self.bridge.recorded.emit(str(path))
            except Exception as exc:self.bridge.error.emit(str(exc))
        threading.Thread(target=work,daemon=True).start();self.result.setText('正在录音 5 秒')
    def recorded(self,path):self.result.setText('录音已保存：'+path)
    def play_recording(self):
        import winsound
        path=Path(__file__).resolve().parents[1]/'logs'/'microphone_test.wav'
        if path.exists():winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC)
        else:self.result.setText('尚无录音')
    def global_hotkey(self):
        try:
            keys=self.settings.get('wake_key','Ctrl+Alt+V').split('+')
            modifiers=(2 if 'Ctrl' in keys else 0)|(1 if 'Alt' in keys else 0)|(4 if 'Shift' in keys else 0)
            user32=ctypes.windll.user32
            if not user32.RegisterHotKey(None,1,modifiers,ord(keys[-1].upper())):
                logging.warning('Hotkey registration failed');return
            class Point(ctypes.Structure):_fields_=[('x',ctypes.c_long),('y',ctypes.c_long)]
            class Message(ctypes.Structure):_fields_=[('hwnd',ctypes.c_void_p),('message',ctypes.c_uint),('wParam',ctypes.c_size_t),('lParam',ctypes.c_ssize_t),('time',ctypes.c_ulong),('pt',Point)]
            message=Message()
            while user32.GetMessageW(ctypes.byref(message),None,0,0)>0:
                if message.message==0x0312:self.on_hotkey()
        except Exception:logging.exception('Global hotkey failed')
    def on_hotkey(self):
        if self.settings.get('wake_mode')=='key':self.dispatcher.key_wake()
    def start_hotkey(self):
        if not self.hotkey_started:
            self.hotkey_started=True;threading.Thread(target=self.global_hotkey,daemon=True).start()
    def set_wake_mode(self,value):
        self.settings['wake_mode']=value;self.save_settings()
        if value=='key':self.start_hotkey()
    def manual_emulator(self,action):
        if self.test_mode.isChecked():self.result.setText('测试模式：未执行控制');return
        self._enqueue_control('manual emulator action',action)
    def manual_browser(self,action):
        if self.test_mode.isChecked():self.result.setText('测试模式：未执行控制');return
        self._enqueue_control('browser_toggle' if action=='toggle' else 'browser',action)
    def switch_control_target(self,_index=None,persist=True):
        kind,item=self.control_target.currentData()
        self.control_stack.setCurrentIndex({'auto':0,'browser':0,'emulator':1,'phoenix':2,'software':3}[kind])
        if kind=='auto':help_text='语音按前台窗口自动选择目标；下方按钮仅用于手动测试浏览器。'
        elif kind=='browser':help_text='语音与手动按钮均控制浏览器视频。播放/暂停先读取真实播放状态。'
        elif kind=='emulator':help_text='MuMu 模拟器软件：启动、关闭、显示在前台或最大化。红果短剧的视频按钮请另选红果短剧。'
        elif kind=='phoenix':help_text='红果短剧安卓 APP：启动、关闭、播放/暂停、上下集和校准。'
        else:help_text=f"控制已配置软件：{item['name']}。启动和关闭使用快捷启动管理中保存的规则。"
        self.control_help.setText(help_text)
        self.target.setText({'auto':'语音目标：自动选择（也可说“木木暂停”或“网页暂停”）',
            'browser':'语音目标：浏览器视频；无需切换前台窗口',
            'emulator':'语音目标：MuMu 模拟器；无需 MuMu 窗口位于前台',
            'phoenix':'手动控制：红果短剧','software':f"手动控制：{item['name']}；视频语音仍自动选择目标" if item else '手动控制：已配置软件'}[kind])
        if persist:
            self.settings['selected_control_target']=kind if kind in ('browser','emulator') else 'auto'
            self.save_settings()
    def control_configured_software(self,action):
        kind,item=self.control_target.currentData()
        if kind not in ('software','phoenix') or not self.dispatcher.launchers:return
        if self.test_mode.isChecked():self.result.setText('测试模式：未执行控制');return
        selected={**item,'action':'close'} if action=='close' else item
        self.result.setText(self.dispatcher.launchers.launch_async(selected))
    def control_mumu(self,action):
        if not self.dispatcher.launchers:return
        item=next((x for x in self.dispatcher.launchers.items() if x.get('type')=='emulator'),None)
        if item:self.result.setText(self.dispatcher.launchers.launch_async({**item,'action':action}))
    def show_configured_window(self,maximize=False):
        kind,item=self.control_target.currentData()
        if kind!='software' or not item:return
        if item.get('type')!='windows':self.result.setText('安卓 APP 没有独立的 Windows 窗口；请选择 MuMu 模拟器');return
        self._enqueue_control('window_software',item.get('path','') if not maximize else ('maximize',item.get('path','')))
    def show_feature_help(self):
        dialog=QDialog(self,Qt.Window|Qt.WindowStaysOnTopHint);dialog.setWindowTitle('功能介绍');dialog.resize(650,600)
        layout=QVBoxLayout(dialog);content=QTextBrowser();content.setHtml('''<h2>小助手功能介绍</h2>
        <h3>语音与输入</h3>
        <p><b>麦克风设备：</b>选择实际录音设备；“麦克风音量”条显示当前输入强度。<br>
        <b>唤醒模式：</b>“唤醒词”需说“小助手”；“直接指令”可直接说低风险视频指令；“快捷键”按设定快捷键后进入连续指令时段。<br>
        <b>麦克风增益：</b>放大输入音量，过大可能失真；右侧＋／－每次调整 0.25。<br>
        <b>置信度阈值：</b>低于此值的识别结果不执行；右侧＋／－每次调整 0.05。<br>
        <b>测试期望指令：</b>语音测试时填要说的词，用于统计正确率。<br>
        <b>语音测试：</b>只识别和统计，不执行控制。<br>
        <b>手动指令：</b>键入完整指令并按回车，可不经过麦克风测试分发。</p>
        <h3>运行状态与识别结果</h3>
        <p><b>识别详情：</b>显示原文、纠正文本、置信度、匹配结果与延迟。<br>
        <b>执行结果：</b>显示控制器回执；“已发送、待确认”表示未验证画面效果。<br>
        <b>测试统计：</b>累计本次语音测试结果。<br>
        <b>扩展连接／网页诊断／指令回执：</b>分别查看浏览器扩展连接、当前视频和网页执行结果。</p>
        <h3>手动控制</h3>
        <p><b>控制对象：</b>自动选择根据前台窗口分发；浏览器、MuMu、已配置软件分别显示自己的按钮。语音说“网页”或“木木”可指定本次目标。<br>
        <b>浏览器：</b>播放/暂停会先查真实状态；上下集按网站按钮；快进/快退 5 秒；全屏/退出全屏控制视频；诊断视频查看标签和播放器。<br>
        <b>MuMu：</b>播放/暂停为红果画面中心点击切换；下一集上滑，上一集下滑；校准按钮保存当前 APP 坐标。<br>
        <b>软件：</b>启动/关闭选中的 Windows 软件或安卓 APP；显示在前台和窗口最大化仅用于 Windows 软件。MuMu 页面也有这两个窗口按钮。</p>
        <h3>工具与配置</h3>
        <p><b>开始/停止监听：</b>控制麦克风识别。<b>录音 5 秒／回放录音：</b>排查音质，录音前先停止监听。<br>
        <b>环境诊断：</b>查看模型、ADB 和 MuMu 状态。<b>快捷启动管理：</b>设置网站、安卓 APP、Windows 软件的名称、语音词和路径。<br>
        <b>复制扩展令牌：</b>复制到浏览器扩展选项中用于本机通信。<b>开机自动启动：</b>登录 Windows 后启动助手，默认关闭。<br>
        <b>系统托盘：</b>关闭主窗口会隐藏；从托盘菜单点“退出”才会释放麦克风等资源。</p>''');layout.addWidget(content)
        dialog.setAttribute(Qt.WA_DeleteOnClose);dialog.show();self.help_dialog=dialog
    def show_browser_diagnostic(self,data):
        details=data.get('details') or {}
        url=details.get('url','')
        playback='无视频' if not details.get('videoCount') else '播放中' if details.get('playing') else '已暂停'
        self.browser_details.setText('浏览器：{browser}　网站：{site}　视频：{count} 个　状态：{playing}\n标签：{title}　结果：{message}'.format(
            browser=details.get('browser','未知'),title=details.get('title','未知'),site=urlparse(url).hostname or '未知',
            count=details.get('videoCount','未知'),playing=playback,message=data.get('message','未知')))
        self.browser_details.setToolTip(url or '没有可用网址')
    def save_settings(self):
        try:
            root=Path(__file__).resolve().parents[1]
            path=root/'config/settings.json'
            current=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            data={**current,**self.settings,'model_path':'models/vosk-model-small-cn-0.22'}
            path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        except Exception:logging.exception('Settings save failed')
    def save_microphone(self):
        self.settings['microphone_name']=self.microphone.currentText().split(': ',1)[-1] if self.microphone.currentData() is not None else ''
        self.save_settings()
    def save_wake_word(self):
        word=self.wake_word_input.text().strip()
        if not word:self.wake_word_input.setText(self.settings.get('wake_word','小助手'));return
        if word!=self.settings.get('wake_word'):
            self.settings['wake_word']=word;self.save_settings();self.result.setText('唤醒词已保存；重新开始监听后生效')
    def install_browser_extension(self):
        import os,webbrowser
        folder=Path(__file__).resolve().parents[1]/'browser_extension'
        try:
            os.startfile(str(folder));webbrowser.open('chrome://extensions')
            self.result.setText('已打开扩展目录和管理页：开启开发者模式，选择“加载已解压的扩展程序”，选中该目录')
        except Exception as exc:self.result.setText('打开插件安装入口失败：'+str(exc))
    def set_autostart(self,enabled):
        try:
            from core.autostart import set_enabled
            set_enabled(enabled,Path(__file__).resolve().parents[1]);self.settings['autostart']=enabled;self.save_settings()
        except Exception as exc:self.autostart.blockSignals(True);self.autostart.setChecked(not enabled);self.autostart.blockSignals(False);self.result.setText(str(exc))
    def quit(self):
        self.tray.hide();QApplication.quit()
    def release_resources(self):
        self.control_stop.set()
        try:self.control_queue.put_nowait((None,None))
        except queue.Full:pass
        self.control_thread.join(timeout=3)
        if self.worker:
            self.worker.stop();self.worker.wait();self.worker=None
        self.tray.hide()
    def fail(self,text):self.status.setText('监听错误：'+text);self.worker=None;self.button.setText('开始监听')
    def diagnose(self):
        from diagnose import report
        try:
            data=report();self.result.setText(f"ADB设备: {data['adb_devices']}；MuMu进程: {data['mumu_running']}；模型: {data['model']}")
        except Exception as exc:self.result.setText(str(exc))
    def edit_launchers(self):
        if not self.dispatcher.launchers:self.result.setText('快捷启动未启用');return
        from ui.launchers import LauncherDialog
        LauncherDialog(self.dispatcher.launchers,self).exec()
        selected=self.control_target.currentText()
        self.control_target.blockSignals(True)
        while self.control_target.count()>3:self.control_target.removeItem(3)
        try:items=self.dispatcher.launchers.items()
        except Exception:
            logging.exception('Failed to refresh control targets');items=[]
        if isinstance(items,list):
            for item in items:
                if item.get('type') in ('windows','android'):self.control_target.addItem(item['name'],('phoenix' if item.get('package')=='com.phoenix.read' else 'software',item))
        index=self.control_target.findText(selected)
        self.control_target.setCurrentIndex(index if index>=0 else 0)
        self.control_target.blockSignals(False);self.switch_control_target()
        self.refresh_launch_table()
    def calibrate(self):
        try:
            emulator=self.dispatcher.emulator;app=emulator.foreground_app()
            if not app:raise RuntimeError('MuMu 未连接或未识别前台 APP')
            action,ok=QInputDialog.getItem(self,'校准','选择按钮',['play','pause','next','previous','forward','backward'],0,False)
            if not ok:return
            pixmap=QPixmap();pixmap.loadFromData(emulator.screenshot())
            dialog=QDialog(self);dialog.setWindowTitle(f"点击 {app['package']} 的 {action} 按钮")
            layout=QVBoxLayout(dialog)
            def selected(x,y):
                emulator.calibrate(app['package'],action,x,y);self.result.setText('已保存校准坐标');dialog.accept()
            layout.addWidget(ScreenshotLabel(pixmap,selected));dialog.exec()
        except Exception as exc:self.result.setText('校准失败：'+str(exc))
    def closeEvent(self,event):
        if self.tray.isVisible():self.hide();event.ignore()
        else:super().closeEvent(event)
