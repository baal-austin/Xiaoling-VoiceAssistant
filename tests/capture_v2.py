"""Capture the running Windows v2 window. Requires the assistant to be closed."""
import sys, traceback
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
import time


def wait(ms):
    deadline = time.monotonic() + ms / 1000
    while time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.015)


from ui_v2.live import LiveWindow
from PIL import Image
import main_v2

out = root / "logs" / "v2_review"
out.mkdir(exist_ok=True)


def sheet(files, dest):
    page = Image.new("RGB", (1280, ((len(files) + 2) // 3) * 310), "#aaaaaa")
    for i, path in enumerate(files):
        im = Image.open(path)
        im.thumbnail((424, 306))
        page.paste(im, (i % 3 * 426, i // 3 * 310))
    page.save(out / dest)


class Review(LiveWindow):
    def __init__(self, *args):
        super().__init__(*args)
        QTimer.singleShot(2200, self.review)

    def review(self):
        try:
            assert self.isVisible()
            print(
                "tray",
                self.backend.tray.isVisible(),
                "mic",
                self.backend.microphone.count(),
                "ADB",
                self.backend._emulator_status,
            )
            for mode, theme in enumerate(["light", "dark"], 1):
                files = []
                self.theme(mode, False)
                for i in range(7):
                    if i == 6:
                        self.show_page(3)
                        self.launch.edit(0)
                        widget = self.launch.editor
                    else:
                        self.sidebar.items[i].click()
                        widget = self
                        assert self.pages.currentIndex() == i
                    wait(160)
                    path = out / f"{theme}_{i}.png"
                    assert widget.grab().save(str(path))
                    files.append(path)
                    if i == 6:
                        widget.reject()
                sheet(files, theme + ".png")
            sheet(sorted((root / "design").glob("*.png")), "reference.png")
            for i in range(6):
                self.show_page(i)
                wait(70)
                print(
                    i,
                    "scroll",
                    self.pages.widget(i).horizontalScrollBar().maximum(),
                    self.pages.widget(i).verticalScrollBar().maximum(),
                )
            self.show_page(0)
            self.close()
            wait(200)
            assert not self.isVisible()
            self.backend.tray.contextMenu().actions()[0].trigger()
            wait(300)
            assert self.isVisible()
            print("tray actions ok")
            if "--second" in sys.argv:
                import subprocess, win32gui

                hwnd = int(self.winId())
                self.close()
                wait(200)
                subprocess.Popen(
                    ["cmd.exe", "/c", "start_v2.bat"],
                    cwd=root,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                for _ in range(60):
                    wait(100)
                    if win32gui.IsWindowVisible(hwnd) and self.isVisible():
                        break
                print(
                    "second launch",
                    win32gui.IsWindowVisible(hwnd),
                    self.isVisible(),
                    win32gui.GetForegroundWindow() == hwnd,
                )
                assert win32gui.IsWindowVisible(hwnd) and self.isVisible()
                self.sidebar.items[2].click()
                assert self.pages.currentIndex() == 2
            print("bridge", self.backend.browser_status.text())
            if "--mic" in sys.argv:
                self.backend.test_mode.setChecked(True)
                readings = []
                self.backend.bridge.level.connect(readings.append)
                self.listen_button.click()
                wait(4500)
                print(
                    "mic callbacks",
                    len(readings),
                    "peak",
                    max(readings, default=None),
                    "worker",
                    bool(self.backend.worker),
                )
                if self.backend.worker:
                    self.saved()
                    wait(4200)
                    print(
                        "mic after grammar reload",
                        len(readings),
                        bool(self.backend.worker),
                    )
                    if self.backend.worker:
                        self.listen_button.click()
                    wait(800)
                print("released", not self.backend.worker and not self.retiring)
            self.diagnose()
            wait(2400)
            print("diagnose", self.backend.result.text())
            print("adb", self.backend._emulator_status)
            if (
                "--local-video" in sys.argv
                and self.backend.browser_status.text().endswith("已连接")
            ):
                if not self.backend.worker and not self.retiring:
                    self.backend.test_mode.setChecked(False)
                    self.local_video()
            if "--mumu" in sys.argv:
                self.mumu()
            self.backend.tray.contextMenu().actions()[-1].trigger()
        except Exception:
            traceback.print_exc()
            QApplication.exit(1)

    def settle(self, seconds=10):
        deadline = time.monotonic() + seconds
        wait(180)
        while self.launch.service.busy or self.backend.control_queue.unfinished_tasks:
            if time.monotonic() > deadline:
                raise TimeoutError(self.backend.result.text())
            wait(100)
        wait(200)
        print(self.backend.result.text()[:85], flush=True)

    def local_video(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading, secrets

        path = "/" + secrets.token_hex(10) + ".html"

        class Page(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != path:
                    return self.send_error(404)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                data = (root / "tests/browser_video_fixture.html").read_bytes()
                self.wfile.write(
                    data.replace(b"browser_video_frame.html", b"about:blank")
                )

        server = ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}" + path
        obj = dict(name="本地视频测试", type="website", url=url)
        try:
            self.run_item(obj, "start")
            self.settle()
            wait(5500)
            for i in range(3):
                self.manual(dict(type="browser"), "诊断视频")
                self.settle(12)
                data = self.dispatcher.browser.last_result.get("details", {})
                if data.get("url") != url or not data.get("videoCount"):
                    break
                print("local fixture playing", data.get("playing"))
                if i < 2:
                    self.manual(dict(type="browser"), "播放 / 暂停")
                    self.settle(22)
        finally:
            self.run_item(obj, "close")
            self.settle()
            server.shutdown()
            server.server_close()

    def mumu(self):
        import json, subprocess

        em = self.dispatcher.emulator
        states = json.loads(
            subprocess.check_output([em.cli, "info", "-v", "all"], timeout=8)
        )
        if len(states) != 1:
            return
        owned = not any(x.get("is_process_started", True) for x in states.values())
        if not owned:
            return
        self.backend.test_mode.setChecked(False)
        self.control.choice.setCurrentText("MuMu 模拟器")
        obj = self.control.choice.currentData()
        assert obj["type"] == "emulator"
        if owned:
            self.manual(obj, "启动")
            self.settle(150)
            for _ in range(40):
                if em.instance_info():
                    break
                wait(1000)
        try:
            print("ADB", em.devices(), "Android", em.android_version())
            print(
                "红果可启动", "com.phoenix.read" in self.launch.service.installed_packages()
            )
            print("status", self.backend._emulator_status)
            for action in ("显示在前台", "窗口最大化"):
                self.manual(obj, action)
                self.settle(15)
                import win32gui

                hwnd = int(em.instance_info()["main_wnd"], 16)
                print(
                    "foreground",
                    win32gui.GetForegroundWindow() == hwnd,
                    "showCmd",
                    win32gui.GetWindowPlacement(hwnd)[1],
                )
        finally:
            if owned:
                self.manual(obj, "关闭")
                self.settle(45)


if __name__ == "__main__":
    import ui_v2.live

    ui_v2.live.LiveWindow = Review
    sys.exit(main_v2.main())
