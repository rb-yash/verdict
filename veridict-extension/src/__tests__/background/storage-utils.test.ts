import { describe, it, expect, vi, beforeEach } from "vitest";
import { getOpenAIKey, setOpenAIKey, getEnabledState, setEnabledState, getBackendUrl, getInternalApiKey } from "@/shared/utils/storage";

const mockStorage: Record<string, unknown> = {};

vi.stubGlobal("chrome", {
  storage: {
    local: {
      get: vi.fn(async (key: string | string[]) => {
        const keys = typeof key === "string" ? [key] : key;
        return Object.fromEntries(keys.map((k) => [k, mockStorage[k]]));
      }),
      set: vi.fn(async (items: Record<string, unknown>) => {
        Object.assign(mockStorage, items);
      }),
    },
  },
});

beforeEach(() => {
  for (const key of Object.keys(mockStorage)) {
    delete mockStorage[key];
  }
  vi.clearAllMocks();
  vi.stubGlobal("chrome", {
    storage: {
      local: {
        get: vi.fn(async (key: string | string[]) => {
          const keys = typeof key === "string" ? [key] : key;
          return Object.fromEntries(keys.map((k) => [k, mockStorage[k]]));
        }),
        set: vi.fn(async (items: Record<string, unknown>) => {
          Object.assign(mockStorage, items);
        }),
      },
    },
  });
});

describe("getOpenAIKey", () => {
  it("returns empty string when not set", async () => {
    expect(await getOpenAIKey()).toBe("");
  });
});

describe("setOpenAIKey / getOpenAIKey", () => {
  it("round-trips correctly", async () => {
    await setOpenAIKey("sk-test-key");
    expect(await getOpenAIKey()).toBe("sk-test-key");
  });
});

describe("getEnabledState", () => {
  it("defaults to false", async () => {
    expect(await getEnabledState()).toBe(false);
  });
});

describe("setEnabledState / getEnabledState", () => {
  it("round-trips correctly", async () => {
    await setEnabledState(true);
    expect(await getEnabledState()).toBe(true);
  });
});

describe("getBackendUrl", () => {
  it("returns hardcoded localhost URL", () => {
    expect(getBackendUrl()).toBe("http://localhost:52419");
  });
});

describe("getInternalApiKey", () => {
  it("returns veridict-local", () => {
    expect(getInternalApiKey()).toBe("veridict-local");
  });
});
