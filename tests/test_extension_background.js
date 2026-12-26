const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const commands = [{id: 'one', action: 'pause'}];
const results = [];
const messages = [];
let workerMessage;
let removedTab;
let updatedTab;
const tab = {id: 7, active: true, windowId: 2, url: 'http://127.0.0.1:8766/browser_video_fixture.html', title: 'test'};
const chrome = {
  storage: {local: {get: async () => ({token: 'test-token'})}},
  tabs: {
    query: async () => [tab],
    sendMessage: async (tabId, command, options) => {
      messages.push([tabId, command.action, options.frameId]);
      if (command.action === 'probe') return options.frameId === 1 ? {hasVideo: true, videoCount: 1, playing: true} : {hasVideo: false, videoCount: 0};
      return {handled: true, message: '视频已暂停'};
    },
    remove: async id => {removedTab = id;},
    update: async id => {updatedTab = id;},
    create: async () => {throw new Error('unexpected duplicate tab');}
  },
  windows: {update: async () => {}},
  webNavigation: {getAllFrames: async () => [{frameId: 0}, {frameId: 1}]},
  alarms: {create() {}, onAlarm: {addListener() {}}},
  runtime: {onMessage: {addListener(fn) {workerMessage = fn;}}}
};
async function fetch(url, options) {
  assert.equal(options.headers['X-Voice-Token'], 'test-token');
  if (url.endsWith('/poll')) return {ok: true, json: async () => commands.splice(0)};
  results.push(JSON.parse(options.body));
  return {ok: true};
}
const context = {chrome, fetch, navigator: {userAgent: 'Chrome'}, URL, AbortSignal, setInterval() {}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../browser_extension/background.js'), 'utf8'), context);
async function waitForResult() {
  for (let i = 0; i < 30 && !results.length; i++) await new Promise(resolve => setTimeout(resolve, 10));
}
(async () => {
  await waitForResult();
  assert.equal(results[0].ok, true);
  assert.equal(results[0].details.frameId, 1);
  assert.ok(messages.some(message => message[1] === 'pause' && message[2] === 1));
  await new Promise(resolve => setTimeout(resolve, 1050));
  commands.push({id: 'two', action: 'close_current_site'});
  workerMessage({kind: 'poll'}, null, () => {});
  for (let i = 0; i < 30 && results.length < 2; i++) await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(removedTab, 7);
  assert.equal(results[1].ok, true);
  await new Promise(resolve => setTimeout(resolve, 1050));
  tab.url = 'https://www.bilibili.com/video/BVtest';
  commands.push({id: 'three', action: 'open_site', url: 'https://bilibili.com/'});
  workerMessage({kind: 'poll'}, null, () => {});
  for (let i = 0; i < 30 && results.length < 3; i++) await new Promise(resolve => setTimeout(resolve, 10));
  assert.equal(updatedTab, 7);
  assert.equal(results[2].ok, true);
  console.log('Extension worker bridge and frame routing: OK');
})().catch(error => {console.error(error);process.exitCode = 1;});
