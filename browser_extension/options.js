const BASE = 'http://127.0.0.1:8765';
const field = id => document.getElementById(id);
const show = (id, value) => {field(id).textContent = value == null || value === '' ? '无' : String(value);};

async function refresh() {
  try {
    const state = await chrome.runtime.sendMessage({kind: 'diagnose_extension'});
    const bridge = state?.bridge || {};
    const page = state?.page || {};
    const details = page.details || {};
    show('service', bridge.pythonService || '未知');
    show('auth', bridge.auth || '未知');
    show('lastCommunication', bridge.lastCommunication);
    show('lastCommand', bridge.lastCommand);
    show('tab', details.url || page.message || '未知');
    show('videoCount', details.videoCount ?? '未知');
    show('playing', details.videoCount == null ? '未知' : details.playing ? '播放中' : '已暂停');
    show('jsResult', bridge.lastJsResult);
    show('error', bridge.lastError || (!page.handled ? page.message : '无'));
  } catch (error) {show('error', `Service Worker 未响应：${error}`);}
}

async function direct(action) {
  try {
    const result = await chrome.runtime.sendMessage({kind: 'direct_control', action});
    show('testResult', `扩展直接 ${action}：${result?.message || '无回执'}`);
  } catch (error) {show('testResult', String(error));}
  await refresh();
}

async function viaPython(action) {
  try {
    const token = field('token').value.trim();
    const response = await fetch(BASE + '/test-command', {
      method: 'POST', headers: {'X-Voice-Token': token, 'Content-Type': 'application/json'},
      body: JSON.stringify({action}), signal: AbortSignal.timeout(2000)
    });
    if (!response.ok) throw Error(`Python 返回 HTTP ${response.status}`);
    await chrome.runtime.sendMessage({kind: 'poll'});
    show('testResult', `Python 已排队 ${action}；等待 JavaScript 回执`);
    setTimeout(refresh, 1200);
  } catch (error) {show('testResult', `Python 路径失败：${error}`);}
}

chrome.storage.local.get('token', data => {field('token').value = data.token || '';refresh();});
field('save').onclick = async () => {
  await chrome.storage.local.set({token: field('token').value.trim()});
  await chrome.runtime.sendMessage({kind: 'poll'});
  setTimeout(refresh, 400);
};
field('refresh').onclick = refresh;
field('directPlay').onclick = () => direct('play');
field('directPause').onclick = () => direct('pause');
field('pythonPlay').onclick = () => viaPython('play');
field('pythonPause').onclick = () => viaPython('pause');
setInterval(refresh, 3000);
