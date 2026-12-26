"""Run only in the optional FunASR environment."""
import os, sys, json, base64, ctypes
from pathlib import Path

out = sys.stdout
sys.stdout = sys.stderr
if os.name == "nt":
    for name in ("msvcp140", "msvcp140_1", "msvcp140_2", "vcruntime140_1"):
        ctypes.WinDLL(
            str(Path(os.environ["SystemRoot"]) / "System32" / (name + ".dll"))
        )
os.environ["HF_HUB_OFFLINE"] = "1"
import torch, numpy as np
from funasr import AutoModel

path = Path(sys.argv[1]).resolve(strict=True)
assert (path / "model.pt").is_file()
model = AutoModel(
    model=str(path),
    device="cpu",
    disable_update=True,
    disable_pbar=True,
    ncpu=3,
    trust_remote_code=False,
)


def recognize(audio):
    result = model.generate(input=audio)
    return result[0]["text"] if result else ""


if "--check" in sys.argv:
    import soundfile

    a, s = soundfile.read(path / "asr_example_hotword.wav", dtype="float32")
    assert s == 16000
    print(recognize(a), file=out)
else:
    print("READY", file=out, flush=True)
    for line in sys.stdin.buffer:
        audio = (
            np.frombuffer(base64.b64decode(line.lstrip(b"!")), dtype="<i2").astype(
                "float32"
            )
            / 32768
        )
        from core.personal import mfcc

        print(
            json.dumps(
                [recognize(audio), mfcc(audio) if line.startswith(b"!") else []]
            ),
            file=out,
            flush=True,
        )
