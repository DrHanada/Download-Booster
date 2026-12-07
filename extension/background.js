const HOST = "download_booster";
const HISTORY_KEY = "downloads";
const MAX_HISTORY = 30;
const activeDownloads = new Map();

browser.runtime.onInstalled.addListener(() => {
  browser.contextMenus.create({ id: "download-booster-parallel", title: "並列ダウンロードで保存", contexts: ["link"] });
  browser.contextMenus.create({ id: "download-booster-current", title: "通常ダウンロードで保存", contexts: ["link"] });
});

browser.contextMenus.onClicked.addListener((info) => {
  if (info.menuItemId === "download-booster-parallel") startDownload(info.linkUrl, true);
  else if (info.menuItemId === "download-booster-current") startDownload(info.linkUrl, false);
});

async function getHistory() {
  const result = await browser.storage.local.get({ [HISTORY_KEY]: [] });
  return result[HISTORY_KEY];
}

async function saveEntry(entry) {
  const history = await getHistory();
  const index = history.findIndex((item) => item.id === entry.id);
  if (index >= 0) history[index] = { ...history[index], ...entry };
  else history.unshift(entry);
  await browser.storage.local.set({ [HISTORY_KEY]: history.slice(0, MAX_HISTORY) });
}

async function startDownload(url, parallel) {
  const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  const settings = await browser.storage.local.get({ saveDirectory: "" });
  const entry = {
    id, url,
    filename: url.split(/[/?#]/).filter(Boolean).pop() || url,
    mode: parallel ? "parallel" : "normal",
    status: "connecting",
    message: "Native hostを起動しています",
    received: 0, total: null,
    startedAt: Date.now(), updatedAt: Date.now()
  };
  await saveEntry(entry);

  let port;
  let settled = false;
  let receivedReady = false;
  const connectionTimer = setTimeout(() => {
    if (!settled && !receivedReady) {
      finish({ ok: false, error: "Native hostから起動応答がありません。Windowsのlauncher.logとnative-host.logを確認してください。" });
    }
  }, 30000);

  const finish = async (result) => {
    if (settled) return;
    settled = true;
    clearTimeout(connectionTimer);
    activeDownloads.delete(id);
    await saveEntry({
      id,
      status: result.cancelled ? "cancelled" : result.ok ? "complete" : "error",
      message: result.message || result.error || (result.cancelled ? "キャンセルしました" : result.ok ? "完了" : "失敗しました"),
      path: result.path || "",
      mode: result.mode || entry.mode,
      fallback: Boolean(result.fallback),
      finishedAt: Date.now(), updatedAt: Date.now(),
      ...(result.ok && result.total ? { received: result.total, total: result.total } : {})
    });
    try { port?.disconnect(); } catch (_) { /* already disconnected */ }
  };

  try {
    port = browser.runtime.connectNative(HOST);
    activeDownloads.set(id, { port, finish });
    port.onMessage.addListener((message) => {
      if (message.type === "ready") {
        receivedReady = true;
        clearTimeout(connectionTimer);
        saveEntry({ id, status: "checking", message: "Native host起動済み。ダウンロード要求を処理しています", updatedAt: Date.now() });
        return;
      }
      if (message.downloadId !== id) return;
      if (message.type === "progress") {
        receivedReady = true;
        clearTimeout(connectionTimer);
        saveEntry({
          id,
          status: message.status || "downloading",
          message: message.message || "ダウンロード中",
          received: message.received || 0,
          total: Number.isFinite(message.total) ? message.total : null,
          updatedAt: Date.now()
        });
      } else if (message.type === "result") {
        finish(message.result || { ok: false, error: "Native hostから不正な応答がありました" });
      }
    });
    port.onDisconnect.addListener(() => {
      clearTimeout(connectionTimer);
      if (settled) return;
      const runtimeError = browser.runtime.lastError;
      const reason = runtimeError?.message || port.error?.message || "Native hostとの接続が切断されました";
      finish({ ok: false, error: reason });
    });
    port.postMessage({ action: "download", downloadId: id, url,
      saveDirectory: settings.saveDirectory, parallel, connections: 4 });
  } catch (error) {
    await finish({ ok: false, error: `Native host を起動できません: ${error.message}` });
  }
}

async function cancelDownload(id) {
  const active = activeDownloads.get(id);
  if (!active) return;
  await saveEntry({ id, status: "cancelling", message: "キャンセルしています…", updatedAt: Date.now() });
  try { active.port.postMessage({ action: "cancel", downloadId: id }); }
  catch (error) { await active.finish({ cancelled: true, message: `キャンセルしました (${error.message})` }); }
}

browser.runtime.onMessage.addListener((message) => {
  if (message?.action === "cancel-download" && typeof message.id === "string") {
    return cancelDownload(message.id).then(() => ({ ok: true }));
  }
  return undefined;
});
