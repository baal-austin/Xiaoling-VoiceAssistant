# 小聆语音助手

小聆是一款运行在 **Windows 11 64 位电脑**上的中文语音控制软件。看视频时，你可以说“小助手，网页暂停”，也可以说“小助手，木木下一集”，让电脑里的安卓模拟器切换短剧。常用网站和软件也能用自己习惯的说法打开。

小聆通过预设指令和自定义语音词执行操作。语音识别在本机完成，无需付费 API 或独立显卡。访问视频网站和在线应用仍需要网络。

[下载 Windows 安装包](https://github.com/baal-austin/Xiaoling-VoiceAssistant/releases/latest/download/Xiaoling-Setup.exe) · [安装步骤](#普通用户安装) · [源码部署](#从源码部署) · [版本记录](https://github.com/baal-austin/Xiaoling-VoiceAssistant/releases)

## 有哪些功能

| 使用场景 | 可以做什么 | 使用条件 |
|---|---|---|
| 浏览器看视频 | 播放、暂停、上下集、按秒快进快退、全屏、关闭标签页 | Chrome 或 Edge 配对扩展，切集取决于网站和具体视频 |
| 用 MuMu 看红果短剧 | 打开或关闭应用、切换播放状态、上下滑动切集 | MuMu 开启本机 ADB 调试，已安装红果短剧 |
| 管理桌面软件 | 启动、关闭、显示在前台、最大化窗口 | 先添加软件路径，窗口操作取决于软件支持情况 |
| 快捷启动 | 用语音打开网站、Windows 软件或安卓应用 | 内置部分视频网站，可以自行添加 |
| 自定义语音 | 修改唤醒词和同义词、测试识别、录入个人声音模板 | 普通别名无需录音，个人录入需要可选的 Paraformer |
| 控制电脑 | 调整音量、静音、锁屏、关机、重启和取消关机 | 电源和锁屏语音指令使用 Vosk，关机和重启需要二次确认 |

## 怎么用

### 第一次试用

1. 打开小聆，在 **语音识别** 页选好麦克风，保留默认唤醒词“小助手”。
2. 回到 **首页概览**，打开 **语音测试模式**，点击 **开始监听**。说“小助手，暂停”，观察音量条、识别文字和匹配指令。测试时不会实际暂停视频。
3. 关闭语音测试模式，说 **“小助手，打开腾讯视频”**。默认浏览器应打开腾讯视频。只打开网址无需先配置浏览器扩展。
4. 想控制播放时，先按下文配对扩展，打开一个视频，再说“小助手，网页暂停”。也可以在 **手动控制** 页选择浏览器视频，用按钮测试。

### 常用语音指令

| 你可以这样说 | 小聆会做什么 |
|---|---|
| 小助手，打开B站 | 打开哔哩哔哩，扩展已连接时优先切换到已有标签页 |
| 小助手，网页继续播放 | 继续播放浏览器中的视频 |
| 小助手，网页快进三十秒 | 将网页视频向前跳过 30 秒 |
| 小助手，网页退出全屏 | 退出视频全屏 |
| 小助手，打开红果短剧 | 尝试启动 MuMu 并打开红果短剧 |
| 小助手，木木下一集 | 在红果短剧播放器中向上滑动一次 |
| 小助手，木木暂停 | 点击画面中心切换播放状态，已经暂停时会恢复播放 |
| 小助手，显示微信 | 将已配置的微信窗口切换到前台 |

默认唤醒后 15 秒内可连续说指令。自动模式会参考前台窗口选择目标。同时开着浏览器和模拟器时，加上“网页”或“木木”可以明确指定这一次控制谁。也可在语音识别页选择快捷键模式（默认 Ctrl+Alt+V）或直接指令模式。外放视频时建议保留唤醒词，减少误触。

### 添加自己的软件

例如要用语音打开微信，进入 **快捷启动 → 添加启动项**，选择 **Windows 软件**，填写名称“微信”，点击 **选择软件** 找到本机的 Weixin.exe。打开语音词填“打开微信”，显示语音词填“显示微信”，保存后即可使用。关闭、最大化和唤醒快捷键按需填写。测试关闭会真实关闭软件，请先保存工作。

添加网站时填写完整网址，添加安卓应用时先连接 MuMu，再选择应用包名。只添加可信程序。

### 修改同义词

在 **语音识别 → 指令展示** 双击右侧“同义词 / 别名”单元格，空白格也能双击。每个说法之间用中文或英文分号隔开，按回车保存，Esc 取消，清空仅删除别名。比如把“停一下”加到暂停，把“下一季”加到下一集。无需录音。修改会更新本地配置，Vosk 监听中会重新加载语法。语音词不能与其他动作冲突，安全确认口令不可用作别名。Vosk 小模型存在词表限制。

浏览器和安卓模拟器共用四个视频动作。说“小助手网页停一下”或“小助手木木下一季”可以指定目标。启动项的打开、关闭、显示和最大化别名也能双击修改。尚无主命令的操作请先到快捷启动页编辑。

### 个人语音录入（可选，需 Paraformer）

1. 在系统设置中选择已配置的 Paraformer，回首页停止监听，进入 **语音识别 → 个人语音录入**。等待麦克风就绪。
2. 选择“下一集”，点“录入一次”，说“下一集”，停顿一秒。不要带唤醒词或设备前缀。重复 3～5 次，选中录音可以试听或删除。
3. 如果总听成“下一季”，选中该录音，展开纠错词典并确认纠错。已在同义词中添加过就无需再次纠错。删除纠错与删除录音相互独立。导入、导出只处理文字规则，不包含声音。
4. 需要声音匹配时勾选启用声音模板。只支持播放、暂停、上一集和下一集。启动应用只支持文字纠错。距离上限越小越严格，建议先保留 0.65。声音模板不能验证说话人身份，避免在外放环境开启直接指令。
5. 点击“测试一次”再说一遍，测试只显示匹配结果，不执行控制。点击“保存并关闭”，回首页开始监听。取消会放弃本次修改。

个人录音和特征以未加密形式保存在 `%LOCALAPPDATA%\Xiaoling\personal.json`，同一 Windows 用户的不同版本共享。不要公开分享此文件。彻底清除个人数据时请退出助手并单独移除该文件。

### 日常使用注意事项

- 没有声音时检查系统静音、麦克风权限和设备选择。可在系统设置中录音 5 秒并回放。更换麦克风、增益或 Vosk 阈值后重新开始监听。
- 关机、重启默认需在 15 秒内再次确认，确认后延迟 30 秒执行。不要用电源操作试音。
- 运行日志位于 `logs`，可能包含识别文字、路径及网页地址，分享前请脱敏。

## 普通用户安装

1. [下载 Xiaoling-Setup.exe](https://github.com/baal-austin/Xiaoling-VoiceAssistant/releases/latest/download/Xiaoling-Setup.exe)，在 Windows 11 64 位电脑上双击运行，确认安装。无需 Python、开发工具或独立显卡。预留 1 GB 空间。此包未经代码签名，请核验发布页 SHA256 后决定是否运行，无需关闭安全防护。
2. 默认安装到 `%LOCALAPPDATA%\Programs\Xiaoling`，生成桌面快捷方式“小聆”。内含 Vosk 中文小模型。没有捆绑 Paraformer、微信、模拟器或浏览器。
3. 在 Windows 隐私设置中允许桌面应用使用麦克风。启动小聆后按[第一次试用](#第一次试用)检查输入。
4. 点击主窗口关闭按钮会隐藏至系统托盘。右键托盘图标选择退出，才能完全关闭助手。

### 配对 Chrome 或 Edge 扩展

1. 在小聆的 **系统设置** 中点击 **安装浏览器插件**，打开扩展目录和浏览器管理页。也可手动访问 `chrome://extensions` 或 `edge://extensions`。
2. 开启开发者模式，点击“加载已解压的扩展程序”，选择安装目录下的 `browser_extension` 文件夹。
3. 回到小聆复制扩展令牌，粘贴到浏览器扩展选项中并保存。刷新视频页面，确认首页显示浏览器扩展已连接。
4. 扩展通过 `127.0.0.1:8765` 与小聆通信，需要访问网页和标签页才能定位播放器。请妥善保管令牌。若控制失败，进入 **手动控制 → 浏览器视频 → 诊断视频 → 查看结果**。

### 连接 MuMu 模拟器

安装 MuMu 和需要的安卓应用，在模拟器设置中开启本机 ADB 调试。小聆会在 C、D 盘标准安装目录寻找 MuMu 工具。非标准安装可退出小聆后在 `config/settings.json` 中填写 `adb_path` 和 `adb_serial`。模拟器启动与关闭需要配套的 `mumu-cli.exe`。先在首页确认连接状态，再进入红果短剧的播放画面测试。

### 卸载

先关闭开机自启，从托盘退出，按需备份配置，再移除安装目录、桌面快捷方式和浏览器扩展。个人录音单独存放，清除方法见上文。当前没有自动升级和独立卸载器。

## 从 0.1.0 升级

1. 托盘退出旧版，备份安装目录中的 config 文件夹。将原安装目录改名，例如 Xiaoling-old，再运行新安装包。遇到启动询问时先选“否”。
2. 如果希望沿用旧配置，将备份的 settings.json、launchers.json、models.json 复制回新版本的 config。保留旧 commands.json 会覆盖新版的默认同义词。模型路径因目录改名而变化时请重新登记。未迁移 settings.json 的用户需重新配对浏览器令牌。
3. 从桌面启动新版，检查麦克风、主题和快捷启动。确认可用后再处理旧目录。安装版和源码版共用单实例锁。

## 可选 Paraformer

程序只在本机读取可信的 FunASR PyTorch 模型。已用 SeACo Paraformer 中文 16 kHz 的示例 WAV 验证过推理。切换时会启动独立 CPU 进程，首次加载可能较慢。没有词级置信度，Vosk 置信度阈值不适用，电源及锁屏等安全指令请切回 Vosk。Whisper 只支持登记。

已有环境可以设置当前用户环境变量 XIAOLING_PARA_PYTHON，值为该环境 python.exe 的完整路径。也会自动查找程序目录或模型祖先目录下的 .venv-paraformer/Scripts/python.exe。以下命令以安装版为例，源码用户把第一行改为进入项目目录。新环境可使用 Python 3.11 x64 和以下 PowerShell 命令，联网安装需要额外磁盘空间。

~~~powershell
Set-Location "$env:LOCALAPPDATA\Programs\Xiaoling"
py -3.11 -m venv .venv-paraformer
$python=".\.venv-paraformer\Scripts\python.exe"
& $python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
& $python -m pip install funasr==1.4.28 modelscope soundfile
& $python -c "from modelscope import snapshot_download;print(snapshot_download('iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch'))"
~~~

进入系统设置，管理本地识别模型，选择 Paraformer，粘贴最后输出的含 model.pt、config.yaml、词表及特征文件的完整目录，添加后在识别模型中选中它。错误见 logs/paraformer.log。请勿加载来源不明的模型。新建 CPU 环境流程尚待独立电脑复测。

## 从源码部署

安装 Windows 版 Python 3.11 x64（含 py 启动器）和 Git。首次需联网安装依赖并下载约 44 MB 的 Vosk 模型。配置从 defaults 初始化，已有配置保留。

~~~powershell
git clone https://github.com/baal-austin/Xiaoling-VoiceAssistant.git
cd Xiaoling-VoiceAssistant
.\setup.ps1
.\start_v2.bat
~~~

调试运行 `.\.venv\Scripts\python.exe main_v2.py`。旧入口为 main.py。源码测试和构建使用以下命令，JS 测试另需 Node.js，构建安装器需 Windows .NET Framework 4.x 的 csc.exe。

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
Get-ChildItem tests/test*.js | ForEach-Object {node $_.FullName}
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\build_win.ps1
.\installer.ps1
~~~

构建产物在 dist。仅发布干净构建，勿上传 config、录音、缓存或个人模型。第三方许可见 [组件说明](THIRD_PARTY.md)。
