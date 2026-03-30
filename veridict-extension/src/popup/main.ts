import { getEnabledState, setEnabledState } from "@/shared/utils/storage";

async function init() {
  const toggle = document.getElementById("toggle") as HTMLInputElement | null;
  const openPanelBtn = document.getElementById("open-panel") as HTMLButtonElement | null;
  const versionEl = document.getElementById("version");

  if (versionEl) {
    versionEl.textContent = `v${chrome.runtime.getManifest().version}`;
  }

  if (toggle) {
    toggle.checked = await getEnabledState();
    toggle.addEventListener("change", async () => {
      await setEnabledState(toggle.checked);
      chrome.runtime.sendMessage({ type: "TOGGLE_CHANGED", payload: { enabled: toggle.checked } }).catch(() => {});
    });
  }

  if (openPanelBtn) {
    openPanelBtn.addEventListener("click", async () => {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      if (tab?.id) {
        await chrome.sidePanel.open({ tabId: tab.id });
        window.close();
      }
    });
  }
}

init();
