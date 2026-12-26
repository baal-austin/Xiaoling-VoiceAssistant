import re
from dataclasses import dataclass
@dataclass
class Command:
    action: str
    seconds: int = 5
    target: str | None = None

def normalize(text, corrections=None):
    text = re.sub(r'[，。！？、,.!?；;：:\s]', '', text).lower()
    for wrong, right in (corrections or {}).items():
        text = text.replace(wrong.lower(), right.lower())
    return text

def parse(text, aliases, wake_word='小助手', require_wake=True):
    text = normalize(text)
    if require_wake:
        if not text.startswith(wake_word): return None
        text = text[len(wake_word):]
    selected=None
    for prefix,kind in (('模拟器','emulator'),('木木','emulator'),('浏览器','browser'),('网页','browser')):
        if text.startswith(prefix):
            text=text[len(prefix):];selected=kind;break
    for action, phrases in aliases.items():
        for phrase in sorted(phrases, key=len, reverse=True):
            if text.startswith(phrase):
                tail=text[len(phrase):]
                if action not in ('forward','backward') and tail:
                    continue
                if action in ('forward','backward') and tail and not re.fullmatch(r'[\d零一二两三四五六七八九十百]+(秒|分钟)',tail):
                    continue
                n = re.search(r'([\d零一二两三四五六七八九十百]+)(秒|分钟)', text)
                if n:
                    number=n.group(1)
                    if number.isdigit():value=int(number)
                    else:
                        digits={c:i for i,c in enumerate('零一二三四五六七八九')};digits['两']=2
                        value=0;part=0
                        for char in number:
                            if char in ('十','百'):
                                part=(part or 1)*(10 if char=='十' else 100);value+=part;part=0
                            else:part=digits.get(char,0)
                        value+=part
                    return Command(action,min(value*(60 if n.group(2)=='分钟' else 1),3600),selected)
                return Command(action,5,selected)
    return None
