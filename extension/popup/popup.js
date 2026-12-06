const mode = document.getElementById("mode");
const directory = document.getElementById("directory");
const status = document.getElementById("status");
const historyList = document.getElementById("history");
const clearButton = document.getElementById("clear-history");

function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit++;
  }
  return `${value.toFixed(1)} ${units[unit]}`;
}

function formatTime(timestamp) {
  if (!timestamp) return "";
  return new Date(timestamp).toLocaleString();
}

function renderHistory(entries) {
  historyList.replaceChildren();
  if (!entries.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "ダウンロード履歴はありません";
    historyList.append(empty);
    return;
  }

  for (const entry of entries) {
    const item = document.createElement("article");
    item.className = `download-item ${entry.status || ""}`;

    const title = document.createElement("strong");
    title.className = "filename";
    title.textContent = entry.filename || entry.url || "ダウンロード";
    title.title = entry.url || "";

    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent = `${entry.mode === "parallel" ? "並列" : "通常"} · ${formatTime(entry.startedAt)}`;

    const message = document.createElement("div");
    message.className = "message";
    message.textContent = entry.message || "待機中";

    item.append(title, meta, message);
    if (entry.status === "downloading" || entry.status === "checking" || entry.status === "connecting") {
      const progress = document.createElement("progress");
      if (Number.isFinite(entry.total) && entry.total > 0) {
        progress.max = entry.total;
        progress.value = Math.min(entry.received || 0, entry.total);
      } else {
        progress.removeAttribute("value");
      }
      item.append(progress);
      const amount = document.createElement("div");
      amount.className = "amount";
      amount.textContent = Number.isFinite(entry.total)
        ? `${formatBytes(entry.received || 0)} / ${formatBytes(entry.total)}`
        : `${formatBytes(entry.received || 0)} を受信`;
      item.append(amount);
    } else if (entry.total > 0) {
      const amount = document.createElement("div");
      amount.className = "amount";
      amount.textContent = `${formatBytes(entry.received || entry.total)}${entry.total ? ` / ${formatBytes(entry.total)}` : ""}`;
      item.append(amount);
    }

    if (entry.path) {
      const path = document.createElement("div");
      path.className = "path";
      path.textContent = `保存先: ${entry.path}`;
      path.title = entry.path;
      item.append(path);
    }
    historyList.append(item);
  }
}

async function refreshHistory() {
  const result = await browser.storage.local.get({ downloads: [] });
  renderHistory(result.downloads);
}

browser.storage.local.get({ mode: "normal", saveDirectory: "" }).then((settings) => {
  mode.value = settings.mode;
  directory.value = settings.saveDirectory;
});

refreshHistory();
browser.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && changes.downloads) renderHistory(changes.downloads.newValue || []);
});

// Keep progress visible while the popup is open, including updates from an
// active Native Messaging connection.
const refreshTimer = setInterval(refreshHistory, 1000);
window.addEventListener("unload", () => clearInterval(refreshTimer));

document.getElementById("save").addEventListener("click", async () => {
  await browser.storage.local.set({ mode: mode.value, saveDirectory: directory.value.trim() });
  status.textContent = "設定を保存しました";
});

clearButton.addEventListener("click", async () => {
  const result = await browser.storage.local.get({ downloads: [] });
  const active = result.downloads.filter((entry) => ["connecting", "checking", "downloading"].includes(entry.status));
  await browser.storage.local.set({ downloads: active });
  status.textContent = "完了済みの履歴を削除しました";
});
