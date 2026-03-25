import { getOpenAIKey, setOpenAIKey } from "@/shared/utils/storage";

const openaiKeyInput = document.getElementById("openai-key") as HTMLInputElement;
const saveBtn = document.getElementById("save-btn") as HTMLButtonElement;
const toggleVisBtn = document.getElementById("toggle-visibility") as HTMLButtonElement;
const statusEl = document.getElementById("status") as HTMLDivElement;
const versionEl = document.getElementById("version");

function showStatus(message: string, type: "success" | "error") {
  statusEl.textContent = message;
  statusEl.className = type;
}

function clearStatus() {
  statusEl.className = "";
  statusEl.textContent = "";
}

async function load() {
  openaiKeyInput.value = await getOpenAIKey();
  if (versionEl) {
    versionEl.textContent = `Veridict v${chrome.runtime.getManifest().version}`;
  }
}

saveBtn.addEventListener("click", async () => {
  clearStatus();
  const key = openaiKeyInput.value.trim();

  if (!key) {
    showStatus("Please enter your OpenAI API key.", "error");
    return;
  }

  if (!key.startsWith("sk-")) {
    showStatus("That doesn't look like an OpenAI key (should start with sk-).", "error");
    return;
  }

  await setOpenAIKey(key);
  showStatus("Saved! You can close this tab.", "success");
});

toggleVisBtn.addEventListener("click", () => {
  const isPassword = openaiKeyInput.type === "password";
  openaiKeyInput.type = isPassword ? "text" : "password";
  toggleVisBtn.textContent = isPassword ? "Hide" : "Show";
});

load();
