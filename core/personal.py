"""Local voice profiles. Audio is kept only on explicit enrollment."""
import audioop, base64, json, math, os
from pathlib import Path
from core.parser import normalize, parse

VIDEO = ("pause", "play", "next", "previous")
ROOT = Path(os.getenv("LOCALAPPDATA", Path.home())) / "Xiaoling" / "personal.json"


def mfcc(samples):
    import numpy as np

    if len(samples) < 400:
        return []
    frames = np.lib.stride_tricks.sliding_window_view(samples, 400)[::320]
    energy = np.sqrt(np.mean(frames**2, axis=1))
    use = np.flatnonzero(energy > max(0.003, energy.max() * 0.09))
    if len(use) < 7:
        return []
    frames = frames[use[0] : use[-1] + 1]
    power = abs(np.fft.rfft(frames * np.hamming(400), 512)) ** 2
    hz = 700 * (np.exp(np.linspace(0, np.log(1 + 7600 / 700), 28)) - 1)
    freq = np.arange(257) * 16000 / 512
    bank = np.array(
        [
            np.maximum(0, np.minimum((freq - a) / (b - a), (c - freq) / (c - b)))
            for a, b, c in zip(hz, hz[1:], hz[2:])
        ]
    )
    dct = np.cos(np.pi / 26 * (np.arange(26) + 0.5)[:, None] * np.arange(1, 14))
    x = np.log(power @ bank.T + 1e-8) @ dct
    x -= x.mean(axis=0)
    return (x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-7)).round(4).tolist()


def distance(a, b):
    n, m = len(a), len(b)
    if min(n, m) < 7 or max(n, m) > 1.55 * min(n, m):
        return math.inf
    prev = [0] + [math.inf] * m
    for i, x in enumerate(a, 1):
        row = [math.inf] * (m + 1)
        k = round(i * m / n)
        for j in range(max(1, k - 6), min(m, k + 6) + 1):
            row[j] = math.dist(x, b[j - 1]) + min(row[j - 1], prev[j], prev[j - 1])
        prev = row
    return prev[m] / max(n, m)


def match(features, profile):
    scores = []
    for key in VIDEO:
        samples = profile.get("samples", {}).get(key, [])
        if len(samples) < 3:
            continue
        scores.append(
            (sorted(distance(features, s["features"]) for s in samples)[1], key)
        )
    scores.sort()
    if not scores or scores[0][0] > profile.get("threshold", 0.65):
        return None
    if len(scores) > 1 and scores[1][0] - scores[0][0] < 0.10:
        return None
    return scores[0][1]


def sample(data, features, text):
    if len(features) < 7 or audioop.rms(data, 2) < 100:
        raise ValueError("声音过短或过轻，请靠近麦克风重录")
    if audioop.max(data, 2) >= 32760:
        raise ValueError("录音削波，请调低增益后重录")
    if len(features) > 150:
        raise ValueError("录音过长，请只说一个短指令")
    return dict(audio=base64.b64encode(data).decode(), features=features, text=text)


def load():
    return json.loads(ROOT.read_text(encoding="utf8")) if ROOT.exists() else {}


def save(profile):
    ROOT.parent.mkdir(parents=True, exist_ok=True)
    tmp = ROOT.with_suffix(".tmp")
    tmp.write_text(json.dumps(profile, ensure_ascii=False), encoding="utf8")
    tmp.replace(ROOT)


def resolve(text, profile, aliases, wake, launchers, template=None):
    head = wake if text.startswith(wake) else ""
    body = text[len(head) :]
    prefix = next((p for p in ("模拟器", "木木", "网页", "浏览器") if body.startswith(p)), "")
    word = body[len(prefix) :]
    if body and (parse(body, aliases, require_wake=False) or launchers.match(body)):
        return text
    if word in ("确认关机", "确认重启", wake) or not word and head:
        return text
    key = profile.get("rules", {}).get(word)
    if key and key.startswith("open:") and not prefix:
        phrase = key[5:]
        obj = launchers.match(phrase)
        if obj and phrase in obj["phrases"] and obj.get("action", "start") == "start":
            return head + phrase
    action = key or template
    if action in VIDEO and aliases.get(action):
        replacement = prefix + aliases[action][0]
        if not launchers.match(replacement):
            return head + replacement
    return text
