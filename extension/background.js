const HOST = "download_booster";
const HISTORY_KEY = "downloads";
const MAX_HISTORY = 30;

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
    message: "Native hostに接続しています",
    received: 0, total: null,
    startedAt: Date.now(), updatedAt: Date.now()
  };
  await saveEntry(entry);

  let port;
  let settled = false;
  const finish = async (result) => {
    if (settled) return;
    settled = true;
    await saveEntry({
      id,
      status: result.ok ? "complete" : "error",
      message: result.message || result.error || (result.ok ? "完了" : "失敗しました"),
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
    port.onMessage.addListener((message) => {
      if (message.type === "progress" && message.downloadId === id) {
        saveEntry({
          id,
          status: message.status || "downloading",
          message: message.message || "ダウンロード中",
          received: message.received || 0,
          total: Number.isFinite(message.total) ? message.total : null,
          updatedAt: Date.now()
        });
      } else if (message.type === "result" && message.downloadId === id) {
        finish(message.result || { ok: false, error: "Native hostから不正な応答がありました" });
      }
    });
    port.onDisconnect.addListener(() => {
      if (settled) return;
      const runtimeError = browser.runtime.lastError;
      const hostError = port.error?.message;
      const reason = runtimeError?.message || hostError ||
        "Native hostが予期せず終了しました。~/.cache/download-booster/native-host.log を確認してください";
      finish({ ok: false, error: reason });
    });
    port.postMessage({
      action: "download", downloadId: id, url,
      saveDirectory: settings.saveDirectory,
      parallel, connections: 4
    });
  } catch (error) {
    await finish({ ok: false, error: `Native host を起動できません: ${error.message}` });
  }
}
