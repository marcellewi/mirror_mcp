// Drafts live only in this worker. Losing a draft requires selecting it again.
importScripts("sites.js");
const drafts = new Map();
const patterns = mirrorSites.map(site => site.pattern);
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({id: "mirror-selection", title: "Revisar selección en Mirror",
    contexts: ["selection"], documentUrlPatterns: patterns});
});
chrome.contextMenus.onClicked.addListener(async (info) => {
  if (info.menuItemId !== "mirror-selection" || info.frameId > 0 || !info.selectionText ||
      info.selectionText.length > 16000) return;
  let page;
  try { page = new URL(info.pageUrl); } catch { return; }
  const site = mirrorSites.find(rule => page.origin === rule.origin && page.pathname.startsWith(rule.prefix));
  if (!site || page.username || page.password) return;
  const thread = page.pathname.slice(site.prefix.length).replace(/\/$/, "");
  if (!/^[\w-]+$/.test(thread)) return;
  const token = crypto.randomUUID();
  drafts.set(token, {source: site.source, thread, text: info.selectionText, expires: Date.now() + 60000});
  setTimeout(() => drafts.delete(token), 60000);
  try {
    await chrome.tabs.create({url: chrome.runtime.getURL("review.html#" + token)});
  } catch {
    drafts.delete(token);
  }
});
chrome.runtime.onMessage.addListener((msg, sender, respond) => {
  if (sender.id !== chrome.runtime.id || !sender.url?.startsWith(chrome.runtime.getURL("review.html#")) ||
      sender.url.split("#")[1] !== msg.token) return;
  const draft = drafts.get(msg.token);
  drafts.delete(msg.token);
  respond(draft && draft.expires > Date.now() ? draft : null);
});
