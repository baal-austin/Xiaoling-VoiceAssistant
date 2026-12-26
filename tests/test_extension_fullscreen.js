const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

let listener;
let clicks = 0;
let fullscreenElement = null;
const player = {contains: element => element === video,
  querySelectorAll: selector => selector === '.bpx-player-ctrl-full' ? [fullButton] : []};
const video = {paused: false, ended: false, clientWidth: 640, clientHeight: 360,
  getClientRects: () => [1], closest: () => player, contains: () => false};
const fullButton = {getClientRects: () => [1], closest: () => null,
  matches: () => false, click() {clicks++; fullscreenElement = fullscreenElement ? null : player;}};
const document = {documentElement: {}, get fullscreenElement() {return fullscreenElement;},
  querySelectorAll: selector => selector === 'video' ? [video] : []};
const context = {chrome: {runtime: {onMessage: {addListener(fn) {listener = fn;}}}},
  document, location: {hostname: 'www.bilibili.com', pathname: '/bangumi/play/ep3854828'},
  getComputedStyle: () => ({visibility: 'visible'}), window: {top: {}, self: {}},
  setInterval() {}, setTimeout(fn) {fn();}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../browser_extension/content.js'), 'utf8'), context);
function send(action) {let response; listener({action}, {}, value => {response = value;}); return response;}

assert.equal(send('fullscreen').handled, true);
assert.equal(clicks, 1);
assert.equal(fullscreenElement, player);
assert.equal(send('fullscreen').handled, true);
assert.equal(clicks, 1, 'repeated fullscreen must not toggle off');
assert.equal(send('exit_fullscreen').handled, true);
assert.equal(clicks, 2);
assert.equal(fullscreenElement, null);

fullButton.click = () => {clicks++;};
assert.equal(send('fullscreen').handled, false, 'a click alone does not prove fullscreen');
assert.equal(fullscreenElement, null);
console.log('Extension player fullscreen: OK');
