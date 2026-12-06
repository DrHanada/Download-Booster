const mode = document.getElementById("mode");
const directory = document.getElementById("directory");
const status = document.getElementById("status");

browser.storage.local.get({ mode: "normal", saveDirectory: "" }).then((settings) => {
  mode.value = settings.mode;
  directory.value = settings.saveDirectory;
  return browser.storage.local.get({ lastStatus: null, lastUpdated: null });
}).then((result) => {
  if (result.lastStatus) {
    status.textContent = result.lastStatus.ok
      ? `${result.lastStatus.message}`
      : `エラー: ${result.lastStatus.error}`;
  }
});

document.getElementById("save").addEventListener("click", async () => {
  await browser.storage.local.set({
    mode: mode.value,
    saveDirectory: directory.value.trim()
  });
  status.textContent = "設定を保存しました";
});
