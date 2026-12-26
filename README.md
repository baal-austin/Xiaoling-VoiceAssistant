# 小聆语音助手

Windows 11 x64 本地中文语音控制。默认使用 Vosk 中文小模型和 CPU，无需付费 API。网页和第三方应用本身可能需要联网。当前为试用版。

## 普通用户安装

1. [下载 Xiaoling-Setup.exe](https://github.com/baal-austin/Xiaoling-VoiceAssistant/releases/latest/download/Xiaoling-Setup.exe)，在 Windows 11 64 位电脑上双击运行，确认安装。无需 Python、开发工具或独立显卡。预留 1 GB 空间。此包未经代码签名，请核验发布页 SHA256 后决定是否运行，无需关闭安全防护。
2. 默认安装到 `%LOCALAPPDATA%\Programs\Xiaoling`，生成桌面快捷方式“小聆”。内含 Vosk 中文小模型。没有捆绑 Paraformer、微信、模拟器或浏览器。
3. 在 Windows 隐私设置中允许桌面应用使用麦克风。进入语音识别页选择设备、唤醒模式和唤醒词。默认唤醒词为“小助手”。首页先打开语音测试，再开始监听，说“小助手暂停”，查看音量、原文和匹配。关闭测试模式后才会控制应用。
4. 点右上角关闭会隐藏至托盘。右键托盘图标退出。更新前退出并备份 config，将旧安装目录改名后再安装。卸载前关闭开机自启，退出后移除安装目录和桌面快捷方式，另在浏览器移除扩展。当前没有自动升级和独立卸载器。

## 功能和使用方法

- 首页显示状态、音量和结果。识别页可调增益和 Vosk 阈值，改动后重新监听。可使用唤醒词、直接指令或快捷键 Ctrl+Alt+V。默认连续指令窗口 15 秒。建议使用耳机并保留唤醒词，直接模式存在误触风险。
- Chrome 或 Edge 用户在系统设置点安装浏览器插件，进入 chrome://extensions 或 edge://extensions，开启开发者模式，加载安装目录里的 browser_extension。复制令牌到扩展选项并保存，刷新视频页。每台电脑首次启动随机生成令牌，已有插件需重新配对。通信使用 127.0.0.1:8765。扩展需读取网页和标签才能找播放器，只在信任时启用。
- 试说“小助手打开腾讯视频”“小助手网页暂停”“小助手网页继续播放”“小助手网页快进三十秒”“小助手全屏”“小助手关闭网站”。上下集取决于站点 DOM、登录权限和剧集。手动控制页可诊断视频。
- MuMu 用户另装模拟器，开启本机 ADB 调试。默认查找 C、D 盘标准安装目录中的 MuMu 工具，非标准安装可在退出后设置 config/settings.json 的 adb_path、adb_serial。MuMu 窗口管理需配套 mumu-cli.exe。安装红果短剧后打开播放器，再说“小助手木木暂停”“小助手木木下一集”。暂停和播放均为中心点击切换。上下滑动效果请看实际画面。
- 快捷启动可添加网站、安卓包名和 Windows EXE，语音别名用中文分号分隔。请只配置可信程序。测试关闭会真实关闭软件，请提前保存文件。微信可设置与应用一致的唤醒快捷键。
- 系统支持音量、锁屏、重启及关机。关机和重启需要再次确认，默认 15 秒内确认，延迟 30 秒。请勿用真机电源操作试音。日志保存在 logs 下，可能包含识别文本、路径和网页地址，分享前请脱敏。
- 故障排查可查看运行日志、系统设置中的环境诊断及录音回放。无音量先检查系统静音和麦克风权限。多个版本共享单实例锁，切换版本先从托盘退出。

## 可选 Paraformer

程序只在本机读取可信的 FunASR PyTorch 模型。已用 SeACo Paraformer 中文 16 kHz 的示例 WAV 验证过推理。切换时会启动独立 CPU 进程，首次加载可能较慢。没有词级置信度，Vosk 置信度阈值不适用，电源及锁屏等安全指令请切回 Vosk。Whisper 只支持登记。

已有环境可以设置当前用户环境变量 XIAOLING_PARA_PYTHON，值为该环境 python.exe 的完整路径。也会自动查找程序目录或模型祖先目录下的 .venv-paraformer/Scripts/python.exe。新环境可使用 Python 3.11 x64 和以下 PowerShell 命令，联网安装需要额外磁盘空间。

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
