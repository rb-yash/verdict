import { describe, it, expect, vi, beforeEach } from "vitest";
import type { AnalysisRequest } from "@/types";
import type { NormalizedContent } from "@/types";

// Mock storage before importing api-client
vi.mock("@/shared/utils/storage", () => ({
  getBackendUrl: vi.fn(() => "http://localhost:52419"),
  getInternalApiKey: vi.fn(() => "veridict-local"),
  getOpenAIKey: vi.fn(async () => "sk-test-openai-key"),
}));

// Mock sse-parser
vi.mock("@/background/sse-parser", () => ({
  parseSSEStream: vi.fn(async () => {}),
}));

import { openSSEConnection } from "@/background/api-client";
import { getOpenAIKey } from "@/shared/utils/storage";
import { parseSSEStream } from "@/background/sse-parser";

const makeRequest = (): AnalysisRequest => ({
  url: "https://example.com/article",
  content: { id: "c1" } as unknown as NormalizedContent,
});

describe("openSSEConnection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getOpenAIKey).mockResolvedValue("sk-test-openai-key");
  });

  it("calls onError when no OpenAI key is set", async () => {
    vi.mocked(getOpenAIKey).mockResolvedValue("");
    const onError = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError, onDone: vi.fn() });
    expect(onError).toHaveBeenCalledOnce();
    expect(onError.mock.calls[0][0].message).toContain("No OpenAI API key");
  });

  it("calls onError when fetch throws a network error", async () => {
    const fetchError = new Error("Network failure");
    vi.stubGlobal("fetch", vi.fn(async () => { throw fetchError; }));

    const onError = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError, onDone: vi.fn() });

    expect(onError).toHaveBeenCalledOnce();
    expect(onError.mock.calls[0][0].message).toBe("Network failure");
  });

  it("calls onError when fetch throws a non-Error value", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw "string-error"; }));

    const onError = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError, onDone: vi.fn() });

    expect(onError).toHaveBeenCalledOnce();
    expect(onError.mock.calls[0][0]).toBeInstanceOf(Error);
  });

  it("calls onError when response is not ok", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: false, status: 401, body: null })));

    const onError = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError, onDone: vi.fn() });

    expect(onError).toHaveBeenCalledOnce();
    expect(onError.mock.calls[0][0].message).toBe("Backend returned 401");
  });

  it("calls onError when response body is null", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, body: null })));

    const onError = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError, onDone: vi.fn() });

    expect(onError).toHaveBeenCalledOnce();
    expect(onError.mock.calls[0][0].message).toBe("Response body is not readable");
  });

  it("calls parseSSEStream and onDone on success", async () => {
    const mockReader = { read: vi.fn(), cancel: vi.fn(), releaseLock: vi.fn() };
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, body: { getReader: () => mockReader } })));
    vi.mocked(parseSSEStream).mockResolvedValue(undefined);

    const onDone = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError: vi.fn(), onDone });

    expect(parseSSEStream).toHaveBeenCalledOnce();
    expect(onDone).toHaveBeenCalledOnce();
  });

  it("calls onError when parseSSEStream throws", async () => {
    const mockReader = { read: vi.fn(), cancel: vi.fn(), releaseLock: vi.fn() };
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, body: { getReader: () => mockReader } })));
    vi.mocked(parseSSEStream).mockRejectedValue(new Error("stream error"));

    const onError = vi.fn();
    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError, onDone: vi.fn() });

    expect(onError).toHaveBeenCalledOnce();
    expect(onError.mock.calls[0][0].message).toBe("stream error");
  });

  it("sends X-API-Key and X-OpenAI-Key headers", async () => {
    const mockFetch = vi.fn(async () => ({
      ok: true, status: 200,
      body: { getReader: () => ({ read: vi.fn(), cancel: vi.fn(), releaseLock: vi.fn() }) },
    }));
    vi.stubGlobal("fetch", mockFetch);
    vi.mocked(parseSSEStream).mockResolvedValue(undefined);

    await openSSEConnection(makeRequest(), { onEvent: vi.fn(), onError: vi.fn(), onDone: vi.fn() });

    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toBe("http://localhost:52419/api/v1/analyze");
    expect((init as RequestInit).headers).toMatchObject({
      "Content-Type": "application/json",
      "X-API-Key": "veridict-local",
      "X-OpenAI-Key": "sk-test-openai-key",
    });
  });
});
