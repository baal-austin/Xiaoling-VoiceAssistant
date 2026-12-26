const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

let listener;
let clicks = 0;
const video = {paused: false, ended: false, clientWidth: 640, clientHeight: 360,
  duration: 100, currentTime: 20, getClientRects: () => [1],
  pause() {this.paused = true;}, play() {this.paused = false; return Promise.resolve();}};
const button = {getClientRects: () => [1], matches: () => true, click() {clicks++;},
  getAttribute: () => '下一集', textContent: '下一集'};
const document = {
  querySelectorAll(selector) {
    if (selector === 'video') return [video];
    if (selector.startsWith('.bpx-player')) return [button];
    return [];
  },
  exitFullscreen: () => Promise.resolve()
};
const context = {chrome: {runtime: {onMessage: {addListener(fn) {listener = fn;}}}},
  document, location: {hostname: 'www.bilibili.com', pathname: '/video/BVtest'}, getComputedStyle: () => ({visibility: 'visible'}),
  window: {top: {}, self: {}}, setInterval() {}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../browser_extension/content.js'), 'utf8'), context);
function send(action, extra = {}) {
  let response;
  listener({action, ...extra}, {}, value => {response = value;});
  return response;
}
assert.equal(send('pause').handled, true);
assert.equal(video.paused, true);
assert.equal(send('forward', {seconds: 30}).handled, true);
assert.equal(video.currentTime, 50);
assert.equal(send('next').handled, true);
assert.equal(clicks, 1);
assert.equal(send('probe', {forAction: 'next'}).hasNavigation, true);
console.log('Extension content controls: OK');
