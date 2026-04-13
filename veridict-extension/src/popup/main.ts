import { getEnabledState, setEnabledState } from "@/shared/utils/storage";

async function init() {
  const toggle = document.getElementById("toggle") as HTMLInputElement | null;
  const openPanelBtn = document.getElementById("open-panel") as HTMLButtonElement | null;
  const versionEl = document.getElementById("version");
  const settingsLink = document.getElementById("settings-link") as HTMLAnchorElement | null;

  if (versionEl) {
    versionEl.textContent = `v${chrome.runtime.getManifest().version}`;
  }

  if (settingsLink) {
    settingsLink.addEventListener("click", (e) => {
      e.preventDefault();
      chrome.runtime.openOptionsPage();
    });
  }

  const updateButtonState = (enabled: boolean) => {
    if (openPanelBtn) {
      openPanelBtn.classList.toggle("disabled", !enabled);
      openPanelBtn.disabled = !enabled;
    }
  };

  if (toggle) {
    const enabled = await getEnabledState();
    toggle.checked = enabled;
    updateButtonState(enabled);

    toggle.addEventListener("change", async () => {
      await setEnabledState(toggle.checked);
      updateButtonState(toggle.checked);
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
