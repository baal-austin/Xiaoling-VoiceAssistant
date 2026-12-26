import audioop, base64, collections, json, logging, os, queue, subprocess, threading, time
from pathlib import Path
from core.speech import SpeechWorker
from core.parser import normalize

ROOT = Path(__file__).resolve().parents[1]


def interpreter(model):
    candidates = [
        os.environ.get("XIAOLING_PARA_PYTHON", ""),
        ROOT / ".venv-paraformer/Scripts/python.exe",
    ]
    candidates.extend(
        p / ".venv-paraformer/Scripts/python.exe" for p in Path(model).parents
    )
    return next((str(p) for p in candidates if p and Path(p).is_file()), None)


class ParaWorker(SpeechWorker):
    ready = False
    training = False
    ticket = 0
    profile = None
    proc = None

    def stop(self):
        super().stop()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()

    def read(self, timeout):
        timer = threading.Timer(timeout, self.proc.kill)
        timer.start()
        try:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("Paraformer 进程退出或超时，详见 logs/paraformer.log")
            return line.decode("utf8").strip()
        finally:
            timer.cancel()

    def _run(self):
        import sounddevice as sd

        try:
            python = interpreter(self.model_path)
            if not python:
                raise RuntimeError("未找到 Paraformer 环境")
            with (ROOT / "logs/paraformer.log").open("wb") as log:
                self.proc = subprocess.Popen(
                    [
                        python,
                        "-X",
                        "utf8",
                        "-u",
                        str(ROOT / "para_runner.py"),
                        self.model_path,
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            if self.stop_event.is_set():
                return
            if self.read(150) != "READY":
                raise RuntimeError("Paraformer 启动异常")
            q = queue.Queue(100)

            def audio(data, *args):
                chunk = audioop.mul(bytes(data), 2, self.gain)
                rms = audioop.rms(chunk, 2)
                if self.stop_event.is_set():
                    return
                try:
                    q.put_nowait((chunk, rms, self.ticket))
                except queue.Full:
                    pass

            with sd.RawInputStream(
                device=self.device,
                samplerate=16000,
                channels=1,
                dtype="int16",
                blocksize=800,
                callback=audio,
            ):
                self.ready = True
                pre = collections.deque(maxlen=5)
                chunks = []
                quiet = 0
                last = ("", 0)
                while not self.stop_event.is_set():
                    try:
                        chunk, rms, captured = q.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    if self.stop_event.is_set():
                        break
                    if self.level:
                        self.level(min(100, rms // 100))
                    if self.training and (not captured or captured != self.ticket):
                        chunks = []
                        quiet = 0
                        pre.clear()
                        continue
                    if not chunks:
                        pre.append(chunk)
                        if rms < 220:
                            continue
                        ticket = captured
                        chunks = list(pre)
                        pre.clear()
                    else:
                        chunks.append(chunk)
                    quiet = quiet + 1 if rms < 150 else 0
                    if quiet < 10 and len(chunks) < 120:
                        continue
                    if self.training and not ticket:
                        chunks = []
                        quiet = 0
                        continue
                    data = b"".join(chunks)
                    chunks = []
                    quiet = 0
                    start = time.monotonic()
                    need = self.training or (self.profile or {}).get("enabled")
                    self.proc.stdin.write(
                        (b"!" if need else b"") + base64.b64encode(data) + b"\n"
                    )
                    self.proc.stdin.flush()
                    raw, features = json.loads(self.read(30))
                    from core.personal import match

                    profile = self.profile or {}
                    template = (
                        match(features, profile)
                        if profile.get("enabled") or self.training
                        else None
                    )
                    text = normalize(raw, self.corrections)
                    now = time.monotonic()
                    if (
                        not text
                        and not template
                        and not self.training
                        or self.stop_event.is_set()
                        or (not self.training and text == last[0] and now - last[1] < 2)
                    ):
                        continue
                    last = (text, now)
                    self.callback(
                        dict(
                            ticket=ticket,
                            training=self.training,
                            features=features if self.training else None,
                            pcm=data if self.training else None,
                            template=template,
                            raw=raw,
                            corrected=text,
                            accepted=True,
                            confidence=0.0,
                            engine="Paraformer",
                            latency_ms=round((now - start) * 1000),
                        )
                    )
        except Exception as exc:
            if not self.stop_event.is_set():
                logging.exception("Paraformer")
                self.error(str(exc))
        finally:
            self.stop()
            if self.proc:
                self.proc.wait()
                self.proc.stdin.close()
                self.proc.stdout.close()
