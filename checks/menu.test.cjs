// Direct event contract check; Chrome's native context menu is outside Playwright.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const extension = path.resolve(__dirname, "../extension");
test("top-level selection, exact origins, expiring one-use review and matching sender", async () => {
  const handlers = {};
  let menu, opened;
  const event = key => ({addListener: fn => {handlers[key] = fn;}});
  const root = "chrome-extension://synthetic/";
  let clock = 1000;
  const chrome = {
    runtime: {id:"synthetic", getURL: p => root + p, onInstalled:event("installed"), onMessage:event("message")},
    contextMenus: {create: m => {menu = m;}, onClicked:event("click")},
    tabs: {create: ({url}) => {opened = url;}}
  };
  const globals = vm.createContext({chrome, URL, crypto: {randomUUID: () => "example-id"},
    Date: {now: () => clock}, setTimeout: () => {}});
  globals.importScripts = name => vm.runInContext(fs.readFileSync(path.join(extension,name),"utf8"),globals);
  vm.runInContext(fs.readFileSync(path.join(extension,"menu.js"),"utf8"),globals);
  handlers.installed();
  assert.deepEqual(Array.from(menu.documentUrlPatterns), ["https://chatgpt.com/c/*", "https://claude.ai/chat/*"]);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(extension,"manifest.json"))).permissions, ["contextMenus"]);
  const info = {pageUrl:"https://chatgpt.com/c/demo?q=ignored", frameId:0, selectionText:"Mi meta es dibujar.", menuItemId:"mirror-selection"};
  for (const bad of [{pageUrl:"https://example.org/c/demo"}, {frameId:2}, {selectionText:"x".repeat(16001)}]) {
    await handlers.click({...info,...bad});
    assert.equal(opened, undefined);
  }
  await handlers.click(info);
  const token = opened.split("#")[1];
  const sender = {id:"synthetic",url:opened};
  let response;
  const receive = (s) => handlers.message({token},s,r=>{response=r;});
  receive({...sender,id:"other"});
  assert.equal(response,undefined);
  receive(sender);
  assert.equal(response.text,info.selectionText);
  assert.equal(response.thread,"demo");
  assert.equal(response.source,"chatgpt");
  receive(sender);
  assert.equal(response,null);
  await handlers.click({...info,pageUrl:"https://claude.ai/chat/demo"});
  clock += 60001;
  receive(sender);
  assert.equal(response,null);
});
