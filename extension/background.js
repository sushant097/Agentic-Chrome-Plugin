chrome.runtime.onInstalled.addListener(() => {
  chrome.storage.sync.get(["serverUrl"], ({ serverUrl }) => {
    if (!serverUrl) {
      chrome.storage.sync.set({ serverUrl: "http://localhost:8080" });
    }
  });

  try {
    chrome.contextMenus.create({
      id: "tabgist_summarize",
      title: "TabGist: Summarize this page",
      contexts: ["page"]
    });
  } catch (e) {
    console.warn("contextMenus.create failed:", e);
  }
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId === "tabgist_summarize") {
    chrome.action.openPopup().catch(err => console.warn("openPopup failed:", err));
  }
});
