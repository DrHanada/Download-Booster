const HOST = "download_booster";

browser.runtime.onInstalled.addListener(() => {
  browser.contextMenus.create({
    id: "download-booster-parallel",
    title: "並列ダウンロードで保存",
    contexts: ["link"]
  });

  browser.contextMenus.create({
    id: "download-booster-current",
    title: "通常ダウンロードで保存",
    contexts: ["link"]
  });
});

browser.contextMenus.onClicked.addListener(async (info) => {
  if (info.menuItemId === "download-booster-parallel") {
    await startDownload(info.linkUrl, true);
  } else if (info.menuItemId === "download-booster-current") {
    await browser.downloads.download({ url: info.linkUrl });
  }
});

async function startDownload(url, parallel) {
  const settings = await browser.storage.local.get({ saveDirectory: "" });
  try {
    const response = await browser.runtime.sendNativeMessage(HOST, {
      action: "download",
      url,
      saveDirectory: settings.saveDirectory,
      parallel,
      connections: 4
    });

    await browser.storage.local.set({
      lastStatus: response,
      lastUpdated: Date.now()
    });
  } catch (error) {
    await browser.storage.local.set({
      lastStatus: {
        ok: false,
        error: `Native host を起動できません: ${error.message}`
      },
      lastUpdated: Date.now()
    });
  }
}
