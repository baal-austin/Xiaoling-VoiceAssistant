const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
let listener;
let selected = '';
const episodes = [203, 204, 205].map(number => ({
  href: `https://www.bilibili.com/bangumi/play/ep${number}`,
  className: 'EpisodeVirtualList_numberItem__GLWgO' + (number === 204 ? ' EpisodeVirtualList_activeNumber__Sm49O' : ''),
  click() { selected = String(number); }
}));
const context = {
  chrome: {runtime: {onMessage: {addListener(fn) { listener = fn; }}}},
  document: {querySelectorAll(selector) { return selector.startsWith('a[class*=') ? episodes : []; }},
  location: {hostname: 'www.bilibili.com', pathname: '/bangumi/play/ep204', href: episodes[1].href},
  getComputedStyle: () => ({visibility: 'visible'}), window: {top: {}, self: {}}, setInterval() {}, URL
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../browser_extension/content.js'), 'utf8'), context);
function send(action) {let result; listener({action}, {}, value => {result = value;}); return result;}
assert.equal(send('next').handled, true);
assert.equal(selected, '205');
assert.equal(send('previous').handled, true);
assert.equal(selected, '203');
console.log('Bilibili bangumi episode DOM adapter: OK');
