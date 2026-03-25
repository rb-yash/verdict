import { BACKEND_URL } from "@/shared/constants";

/** Internal auth key — matches the backend's default "veridict-local". */
const INTERNAL_API_KEY = "veridict-local";

export function getBackendUrl(): string {
  return BACKEND_URL;
}

export function getInternalApiKey(): string {
  return INTERNAL_API_KEY;
}

export async function getOpenAIKey(): Promise<string> {
  const result = await chrome.storage.local.get("veridict_openai_key");
  return result["veridict_openai_key"] ?? "";
}

export async function setOpenAIKey(key: string): Promise<void> {
  await chrome.storage.local.set({ veridict_openai_key: key });
}

export async function getEnabledState(): Promise<boolean> {
  const result = await chrome.storage.local.get("veridict_enabled");
  return result["veridict_enabled"] ?? false;
}

export async function setEnabledState(enabled: boolean): Promise<void> {
  await chrome.storage.local.set({ veridict_enabled: enabled });
}
