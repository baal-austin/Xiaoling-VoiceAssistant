import json, queue, threading, time, audioop, wave
from core.grammar import grammar_json
from core.parser import normalize
class SpeechWorker:
    def __init__(self, model_path, device, callback, error, level=None, confidence=.55, aliases=None, wake_word='小助手', gain=1.0, corrections=None, launcher_items=None):
        self.model_path,self.device,self.callback,self.error=model_path,device,callback,error
        self.level,self.confidence=level,confidence
        self.aliases,self.wake_word,self.gain,self.corrections=aliases or {},wake_word,gain,corrections or {}
        self.launcher_items=launcher_items or []
        self.stop_event=threading.Event()
    def start(self):
        self.stop_event.clear(); self.thread=threading.Thread(target=self._run,daemon=True); self.thread.start()
    def stop(self): self.stop_event.set()
    def wait(self,timeout=3):
        if hasattr(self,'thread') and self.thread.is_alive():self.thread.join(timeout)
    def _run(self):
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
            q=queue.Queue(maxsize=20); model=Model(self.model_path)
            rec=KaldiRecognizer(model,16000,grammar_json(self.aliases,self.wake_word,self.launcher_items)) if self.aliases else KaldiRecognizer(model,16000)
            rec.SetWords(True); started=time.monotonic()
            def audio(indata,frames,t,status):
                data=audioop.mul(bytes(indata),2,self.gain)
                if self.level:self.level(min(100,int(audioop.rms(data,2)/100)))
                try:q.put_nowait(data)
                except queue.Full:pass
            last=('',0)
            with sd.RawInputStream(samplerate=16000,blocksize=4000,device=self.device,dtype='int16',channels=1,callback=audio):
                while not self.stop_event.is_set():
                    try:data=q.get(timeout=.2)
                    except queue.Empty:continue
                    if rec.AcceptWaveform(data):
                        result=json.loads(rec.Result()); words=result.get('result',[])
                        confidence=sum(w.get('conf',0) for w in words)/len(words) if words else 0.0
                        raw=result.get('text','')
                        corrected=normalize(raw,self.corrections)
                        if corrected and not(corrected==last[0] and time.monotonic()-last[1]<2):
                            last=(corrected,time.monotonic())
                            self.callback({'raw':raw,'corrected':corrected,'confidence':confidence,'latency_ms':round((time.monotonic()-started)*1000),'accepted':confidence>=self.confidence})
                        started=time.monotonic()
        except Exception as exc:self.error(str(exc))


def record_sample(path, device, seconds=5, gain=1.0):
    import sounddevice as sd
    frames=[]
    with sd.RawInputStream(samplerate=16000,channels=1,dtype='int16',device=device) as stream:
        for _ in range(int(seconds*4)):
            data,_=stream.read(4000);frames.append(audioop.mul(bytes(data),2,gain))
    with wave.open(str(path),'wb') as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(16000);wav.writeframes(b''.join(frames))
    return path
