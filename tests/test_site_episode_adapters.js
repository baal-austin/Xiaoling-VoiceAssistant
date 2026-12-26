const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../browser_extension/content.js'), 'utf8');
function check(hostname, pathname, selector, activeClass) {
  let listener;
  let clicked = '';
  const episodes = [1, 2, 3].map(n => ({
    classList: {contains: name => name === activeClass && n === 2},
    click() {clicked = String(n);}
  }));
  const document = {querySelectorAll: query => query === selector ? episodes : []};
  const context = {chrome: {runtime: {onMessage: {addListener(fn) {listener = fn;}}}},
    document, location: {hostname, pathname}, window: {top: {}, self: {}}, setInterval() {},
    getComputedStyle: () => ({visibility: 'visible'})};
  vm.runInNewContext(source, context);
  function send(action) {let response; listener({action}, {}, value => {response = value;}); return response;}
  assert.equal(send('previous').handled, true);
  assert.equal(clicked, '1');
  assert.equal(send('next').handled, true);
  assert.equal(clicked, '3');
}
check('www.mgtv.com', '/b/648984/22876251.html',
  '.mgtv-player-aside-number-selector__grid button.mgtv-player-aside-number-selector__item[data-video-id]',
  'mgtv-player-aside-number-selector__item--active');
check('v.qq.com', '/x/cover/mzc002001plkc0p/n4103er4ig4.html',
  '.episode-list .episode-item[data-video-idx]', 'selected');
console.log('Mango and Tencent episode DOM adapters: OK');
