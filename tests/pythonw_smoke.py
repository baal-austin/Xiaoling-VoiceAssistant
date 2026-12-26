"""Manual check: pythonw tests/pythonw_smoke.py; inspect logs/pythonw_vosk_check.txt."""
from pathlib import Path
import traceback

root=Path(__file__).resolve().parents[1]
target=root/'logs'/'pythonw_vosk_check.txt'
try:
    from vosk import Model,KaldiRecognizer
    model=Model(str(root/'models'/'vosk-model-small-cn-0.22'))
    KaldiRecognizer(model,16000)
    target.write_text('ok',encoding='utf-8')
except Exception:
    target.write_text(traceback.format_exc(),encoding='utf-8')
    raise
