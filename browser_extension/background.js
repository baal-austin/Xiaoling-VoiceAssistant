const BASE = 'http://127.0.0.1:8765';
const bridgeState = {pythonService: '未检测', auth: '未检测', lastCommunication: null,
  lastCommand: null, lastJsResult: null, lastError: null};

async function sendToFrame(tabId, frameId, message) {
  try { return await chrome.tabs.sendMessage(tabId, message, {frameId}); }
  catch { return null; }
}

async function controlVideo(command) {
  const tabs = (await chrome.tabs.query({})).filter(tab => tab.id && /^https?:\/\//.test(tab.url || ''));
  const [focusedTab] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
  tabs.sort((a, b) => Number(b.id === focusedTab?.id) - Number(a.id === focusedTab?.id) ||
    Number(b.active) - Number(a.active));
  const candidates = [];
  for (const tab of tabs) {
    let frames;
    try { frames = await chrome.webNavigation.getAllFrames({tabId: tab.id}) || []; }
    catch { continue; }
    for (const frame of frames) {
      const probe = await sendToFrame(tab.id, frame.frameId, {action: 'probe', forAction: command.action});
      if (probe?.hasVideo || probe?.hasNavigation) candidates.push({tab, frameId: frame.frameId, probe});
    }
    if (tab.id === focusedTab?.id && candidates.length) break;
  }
  if (!candidates.length) return {handled: false, message: '未找到可控制的网页视频'};
  // Prefer the current tab, then a video that is actually playing.
  candidates.sort((a, b) => Number(b.tab.id === focusedTab?.id) - Number(a.tab.id === focusedTab?.id) ||
    Number(b.tab.active) - Number(a.tab.active) ||
    (['next', 'previous'].includes(command.action) ? Number(b.probe.hasNavigation) - Number(a.probe.hasNavigation) :
      Number(b.probe.playing) - Number(a.probe.playing)) ||
    Number(b.probe.playing) - Number(a.probe.playing));
  for (const candidate of candidates) {
    const response = await sendToFrame(candidate.tab.id, candidate.frameId, command);
    const details = {browser: navigator.userAgent.includes('Edg/') ? 'Edge' : 'Chrome',
      url: candidate.tab.url, title: candidate.tab.title, tabId: candidate.tab.id,
      frameId: candidate.frameId, active: !!candidate.tab.active,
      focused: candidate.tab.id === focusedTab?.id, videoCount: candidate.probe.videoCount || 0,
      playing: !!candidate.probe.playing};
    if (response?.handled) return {...response, details};
    if (candidate.tab.active && response?.message) return {...response, details};
  }
  return {handled: false, message: '视频或剧集按钮未定位'};
}

async function diagnose() {
  const [tab] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
  if (!tab?.id) return {handled: false, message: '没有活动浏览器标签页'};
  let frames = [];
  try {frames = await chrome.webNavigation.getAllFrames({tabId: tab.id}) || [];}
  catch (error) {return {handled: false, message: '无法枚举标签页 frame：' + error};}
  let count = 0;
  let playing = false;
  let selectedFrame = 0;
  for (const frame of frames) {
    const probe = await sendToFrame(tab.id, frame.frameId, {action: 'probe'});
    count += probe?.videoCount || 0;
    if (probe?.playing) {playing = true; selectedFrame = frame.frameId;}
  }
  const details = {browser: navigator.userAgent.includes('Edg/') ? 'Edge' : 'Chrome',
    url: tab.url, title: tab.title, tabId: tab.id, frameId: selectedFrame,
    active: true, focused: true, videoCount: count, playing};
  return {handled: true, message: count ? '已检测到网页视频' : '活动标签页没有视频', details};
}

async function handle(command) {
  if (command.action === 'diagnose') return diagnose();
  if (command.action === 'close_current_site') {
    const [tab] = await chrome.tabs.query({active: true, lastFocusedWindow: true});
    let chosen = tab;
    if (!chosen?.id || !/^https?:\/\//.test(chosen.url || '')) {
      const tabs = await chrome.tabs.query({});
      for (const candidate of tabs.filter(t => /^https?:\/\//.test(t.url || '')).sort((a,b) => Number(b.active)-Number(a.active))) {
        let frames = [];
        try {frames = await chrome.webNavigation.getAllFrames({tabId: candidate.id}) || [];} catch {continue;}
        for (const frame of frames) {
          const probe = await sendToFrame(candidate.id, frame.frameId, {action: 'probe'});
          if (probe?.hasVideo && probe.playing) {chosen = candidate;break;}
        }
        if (chosen !== tab) break;
      }
    }
    if (!chosen?.id || !/^https?:\/\//.test(chosen.url || '')) return {handled: false, message: '未找到活动网站或明确播放的视频标签'};
    await chrome.tabs.remove(chosen.id);
    return {handled: true, message: '已关闭网站标签页', details: {url: chosen.url, title: chosen.title, tabId: chosen.id}};
  }
  if (command.action === 'open_site' || command.action === 'close_site') {
    const wanted = new URL(command.url);
    const tabs = await chrome.tabs.query({});
    const matches = tabs.filter(tab => {try {
      const found = new URL(tab.url);
      return found.hostname.replace(/^www\./,'') === wanted.hostname.replace(/^www\./,'') &&
        (wanted.pathname === '/' || found.pathname === wanted.pathname);
    } catch {return false;}});
    const chosen = matches.find(tab => tab.active) || matches[0];
    if (command.action === 'close_site') {
      if (!chosen) return {handled: false, message: '未找到网站标签页'};
      await chrome.tabs.remove(chosen.id);
      return {handled: true, message: '已关闭网站标签页', details: {url: chosen.url, title: chosen.title, tabId: chosen.id}};
    }
    if (chosen) {
      await chrome.tabs.update(chosen.id, {active: true});
      await chrome.windows.update(chosen.windowId, {focused: true});
    } else await chrome.tabs.create({url: command.url});
    return {handled: true, message: chosen ? '已切换现有标签页' : '已打开新标签页'};
  }
  return controlVideo(command);
}

let polling = false;
let lastPoll = 0;
async function poll() {
  if (polling || Date.now() - lastPoll < 1000) return;
  polling = true;
  lastPoll = Date.now();
  try {
    const {token} = await chrome.storage.local.get('token');
    if (!token) {bridgeState.auth = '未设置令牌';bridgeState.lastError = '请在扩展选项保存本地令牌';return;}
    const headers = {'X-Voice-Token': token};
    const response = await fetch(BASE + '/poll', {headers, signal: AbortSignal.timeout(2000)});
    bridgeState.pythonService = '已连接';
    bridgeState.auth = response.status === 403 ? '认证失败' : response.ok ? '已认证' : `HTTP ${response.status}`;
    bridgeState.lastCommunication = new Date().toLocaleString();
    if (!response.ok) {bridgeState.lastError = `Python 服务返回 HTTP ${response.status}`;return;}
    bridgeState.lastError = null;
    for (const command of await response.json()) {
      bridgeState.lastCommand = `${command.action} (${command.id})`;
      let result;
      try { result = await handle(command); }
      catch (error) { result = {handled: false, message: String(error)}; }
      bridgeState.lastJsResult = result.message || '无结果';
      bridgeState.lastError = result.handled ? null : bridgeState.lastJsResult;
      await fetch(BASE + '/result', {
        method: 'POST', headers: {...headers, 'Content-Type': 'application/json'},
        body: JSON.stringify({id: command.id, ok: !!result.handled, message: result.message || '执行失败', details: result.details || null}),
        signal: AbortSignal.timeout(2000)
      });
    }
  } catch (error) {
    bridgeState.pythonService = '未连接';bridgeState.lastError = String(error);
  }
  finally { polling = false; }
}

chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (message?.kind === 'window_fullscreen' && sender.tab?.windowId) {
    (async () => {
      const windowId = sender.tab.windowId;
      const key = `fullscreen_previous_${windowId}`;
      if (message.active) {
        const current = await chrome.windows.get(windowId);
        if (current.state !== 'fullscreen') {
          await chrome.storage.local.set({[key]: current.state});
          await chrome.windows.update(windowId, {state: 'fullscreen'});
        }
      } else {
        const saved = (await chrome.storage.local.get(key))[key];
        if (!saved) return {ok: false, message: '浏览器未由助手进入全屏'};
        await chrome.windows.update(windowId, {state: saved});
        await chrome.storage.local.remove(key);
      }
      return {ok: true};
    })().then(reply).catch(error => reply({ok: false, message: String(error)}));
    return true;
  }
  if (message?.kind === 'poll') {poll();reply({ok: true});}
  if (message?.kind === 'diagnose_extension') {
    diagnose().then(page => reply({bridge: bridgeState, page})).catch(error => reply({bridge: bridgeState, page: {handled: false, message: String(error)}}));
    return true;
  }
  if (message?.kind === 'direct_control' && ['play','pause'].includes(message.action)) {
    controlVideo({action: message.action}).then(result => {
      bridgeState.lastCommand = `扩展直接 ${message.action}`;
      bridgeState.lastJsResult = result.message || '无结果';
      bridgeState.lastError = result.handled ? null : bridgeState.lastJsResult;
      reply(result);
    }).catch(error => reply({handled: false, message: String(error)}));
    return true;
  }
});
chrome.alarms.create('poll', {periodInMinutes: 0.5});
chrome.alarms.onAlarm.addListener(poll);
poll();
