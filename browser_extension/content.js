const siteSelectors = {
  'bilibili.com': {next: '.bpx-player-ctrl-btn-next,.bilibili-player-video-btn-next,[aria-label*="下一话"],[title*="下一话"]', previous: '[aria-label*="上一集"],[title*="上一集"],[aria-label*="上一话"],[title*="上一话"]'},
  'v.qq.com': {next: '[aria-label*="下一集"],[title*="下一集"]', previous: '[aria-label*="上一集"],[title*="上一集"]'},
  'mgtv.com': {next: '[aria-label*="下一集"],[title*="下一集"],[data-action="next"]', previous: '[aria-label*="上一集"],[title*="上一集"],[data-action="prev"]'},
  'iqiyi.com': {next: '[aria-label*="下一集"],[title*="下一集"]', previous: '[aria-label*="上一集"],[title*="上一集"]'},
  'youku.com': {next: '[aria-label*="下一集"],[title*="下一集"]', previous: '[aria-label*="上一集"],[title*="上一集"]'}
};

function visible(element) {
  return !!element.getClientRects().length && getComputedStyle(element).visibility !== 'hidden';
}

function video() {
  const videos = [...document.querySelectorAll('video')].filter(visible);
  const ad = element => /(^|[-_ ])ad($|[-_ ])|advert/i.test(
    [element.id, element.className, element.parentElement?.id, element.parentElement?.className].join(' '));
  videos.sort((a, b) => Number(ad(a)) - Number(ad(b)) ||
    Number(!b.paused && !b.ended) - Number(!a.paused && !a.ended) ||
    (b.clientWidth * b.clientHeight) - (a.clientWidth * a.clientHeight));
  return videos[0] || null;
}

const fullscreenSelectors = {
  'bilibili.com': '.bpx-player-ctrl-full',
  'v.qq.com': '[aria-label="全屏"],[title="全屏"]',
  'mgtv.com': '[aria-label="全屏"],[title="全屏"]'
};

function playerFullscreenButton(v) {
  const site = Object.keys(fullscreenSelectors).find(host => location.hostname.endsWith(host));
  if (!site) return null;
  const root = v.closest?.('.bpx-player-container,.bpx-player-wrap,.txp_player,.txp-video-wrap,.mgtv-player');
  if (!root) return null;
  const candidates = [...root.querySelectorAll(fullscreenSelectors[site])];
  return candidates.find(button => visible(button) && !button.closest?.('.bpx-player-ctrl-web,.bpx-player-ctrl-wide') &&
    !button.matches?.('.bpx-player-ctrl-web,.bpx-player-ctrl-wide')) || null;
}

function playerIsFullscreen(v) {
  const element = document.fullscreenElement;
  return !!element && element !== document.documentElement &&
    (element.contains(v) || v.contains?.(element));
}

function clickPlayerFullscreen(v, exit, reply) {
  const active = playerIsFullscreen(v);
  if (active === !exit) {
    reply({handled: true, message: exit ? '播放器已退出全屏' : '播放器已经处于全屏'});
    return;
  }
  if (exit && !active) {
    reply({handled: false, message: '当前不是播放器全屏；没有修改浏览器或网页布局'});
    return;
  }
  if (!exit && document.fullscreenElement) {
    reply({handled: false, message: '其他元素已处于全屏，未切换播放器状态'});
    return;
  }
  const button = playerFullscreenButton(v);
  if (!button) {
    reply({handled: false, message: '未找到当前网站的播放器全屏按钮；不会使用网页全屏或宽屏'});
    return;
  }
  button.click();
  // Player handlers can complete the Fullscreen API asynchronously.
  setTimeout(() => {
    const changed = playerIsFullscreen(v) === !exit;
    reply({handled: changed, message: changed ?
      (exit ? '播放器已退出全屏' : '播放器已进入真正全屏') :
      '播放器全屏按钮已点击，但全屏状态未改变；浏览器可能拒绝了非用户手势'});
  }, 350);
}

function episodeButton(action) {
  const direction = action === 'next' ? 1 : -1;
  // Bilibili bangumi React player: inspected on ep3854828. Episodes are
  // numbered anchors; the current one has EpisodeVirtualList_activeNumber.
  if (location.hostname.endsWith('bilibili.com') && location.pathname.startsWith('/bangumi/play/')) {
    const episodes = [...document.querySelectorAll('a[class*="EpisodeVirtualList_numberItem"]')]
      .filter(element => /^\/bangumi\/play\/ep\d+/.test(new URL(element.href, location.href).pathname));
    const current = episodes.findIndex(element => String(element.className).includes('EpisodeVirtualList_activeNumber'));
    if (current >= 0) return episodes[current + direction] || null;
    return null;
  }
  if (location.hostname.endsWith('mgtv.com') && /^\/b\/\d+\/\d+\.html/.test(location.pathname)) {
    const episodes = [...document.querySelectorAll('.mgtv-player-aside-number-selector__grid button.mgtv-player-aside-number-selector__item[data-video-id]')];
    const current = episodes.findIndex(element => element.classList.contains('mgtv-player-aside-number-selector__item--active'));
    return current < 0 ? null : episodes[current + direction] || null;
  }
  if (location.hostname === 'v.qq.com' && location.pathname.startsWith('/x/cover/')) {
    const episodes = [...document.querySelectorAll('.episode-list .episode-item[data-video-idx]')];
    const current = episodes.findIndex(element => element.classList.contains('selected'));
    return current < 0 ? null : episodes[current + direction] || null;
  }
  const site = Object.keys(siteSelectors).find(host => location.hostname.endsWith(host));
  const selector = site && siteSelectors[site][action];
  const words = action === 'next' ? ['下一集', '下集', '下一话'] : ['上一集', '上集', '上一话'];
  const candidates = selector ? [...document.querySelectorAll(selector)] : [];
  candidates.push(...document.querySelectorAll('button,[role="button"],a,[aria-label],[title]'));
  return candidates.find(element => visible(element) && !element.disabled &&
    (selector && element.matches(selector) || words.some(word =>
      [element.getAttribute('aria-label'), element.getAttribute('title'),
        element.textContent?.trim().length < 24 ? element.textContent?.trim() : '']
        .some(value => value?.includes(word)))));
}

chrome.runtime.onMessage.addListener((command, sender, reply) => {
  const v = video();
  if (command.action === 'probe') {
    reply({hasVideo: !!v, videoCount: [...document.querySelectorAll('video')].filter(visible).length,
      playing: !!v && !v.paused && !v.ended,
      hasNavigation: ['next','previous'].includes(command.forAction) && !!episodeButton(command.forAction)});
    return;
  }
  try {
    if (command.action === 'next' || command.action === 'previous') {
      const button = episodeButton(command.action);
      if (!button) {reply({handled: false, message: '未找到上一集或下一集按钮'});return;}
      button.click();
      reply({handled: true, message: '已点击剧集按钮；播放结果待确认'});
      return;
    }
    if (command.action === 'exit_fullscreen') {
      if (!v) {reply({handled: false, message: '当前页面没有可见的视频'});return;}
      clickPlayerFullscreen(v, true, reply);
      return true;
    }
    if (!v) {reply({handled: false, message: '当前页面没有可见的视频'});return;}
    switch (command.action) {
      case 'play':
        v.play().then(() => reply({handled: !v.paused, message: v.paused ? '播放未生效' : '视频已播放'}))
          .catch(error => reply({handled: false, message: String(error)}));
        return true;
      case 'pause': v.pause();reply({handled: v.paused, message: v.paused ? '视频已暂停' : '暂停未生效'});return;
      case 'forward': case 'backward': {
        if (!Number.isFinite(v.duration)) {reply({handled: false, message: '无法读取视频时长'});return;}
        const delta = (command.action === 'forward' ? 1 : -1) * (command.seconds || 5);
        v.currentTime = Math.max(0, Math.min(v.duration, v.currentTime + delta));
        reply({handled: true, message: '已设置视频进度；效果待确认'});return;
      }
      case 'mute': v.muted = !v.muted;reply({handled: true, message: v.muted ? '视频已静音' : '视频已取消静音'});return;
      case 'fullscreen':
        clickPlayerFullscreen(v, false, reply);
        return true;
      default: reply({handled: false, message: '不支持的视频指令'});return;
    }
  } catch (error) {reply({handled: false, message: String(error)});}
});

// A top-level content script wakes the MV3 worker while a website is open.
// Worker timers are not reliable after the worker becomes idle.
if (window.top === window) {
  const wakeWorker = () => chrome.runtime.sendMessage({kind: 'poll'}).catch(() => {});
  wakeWorker();
  setInterval(wakeWorker, 2000);
}
