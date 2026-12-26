"""Small Vosk phrase grammar built from the configured command aliases."""
import json
import re


def phrases(aliases, wake_word, launcher_items=None):
    # This small Chinese Vosk graph accepts single Han characters; multi-character
    # aliases may be OOV and silently removed from the dynamic grammar.
    def tokens(value):
        value=value.replace(' ','').replace('TV','电视').replace('tv','电视').replace('B站','哔站').replace('b站','哔站')
        return ' '.join(re.findall(r'浏览器|芒果|.',value))
    result = {tokens(wake_word), '[unk]'}
    for variants in aliases.values():
        for phrase in variants:
            if '恢' in phrase:  # absent from vosk-model-small-cn-0.22 graph
                continue
            result.add(tokens(phrase))
            result.add(tokens(wake_word + phrase))
            for prefix in ('木木','模拟器','网页','浏览器'):
                result.add(tokens(prefix+phrase))
                result.add(tokens(wake_word+prefix+phrase))
    for item in launcher_items or []:
        for phrase in item.get('phrases',[])+item.get('close_phrases',[])+item.get('show_phrases',[])+item.get('maximize_phrases',[]):
            result.add(tokens(phrase));result.add(tokens(wake_word+phrase))
    result.update((tokens('确认关机'),tokens('确认重启')))
    return sorted(result)


def grammar_json(aliases, wake_word, launcher_items=None):
    return json.dumps(phrases(aliases, wake_word, launcher_items), ensure_ascii=False)
