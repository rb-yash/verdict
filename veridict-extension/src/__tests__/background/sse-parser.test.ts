import { describe, it, expect, vi } from "vitest";
import { parseSSEStream } from "@/background/sse-parser";

function makeReader(chunks: string[]): ReadableStreamDefaultReader<Uint8Array> {
  let i = 0;
  const encoder = new TextEncoder();
  return {
    read: vi.fn(async () => {
      if (i >= chunks.length) return { done: true, value: undefined };
      return { done: false, value: encoder.encode(chunks[i++]) };
    }),
    cancel: vi.fn(),
    releaseLock: vi.fn(),
  } as unknown as ReadableStreamDefaultReader<Uint8Array>;
}

describe("parseSSEStream", () => {
  it("parses a single complete event", async () => {
    const reader = makeReader([
      'id: 1\nevent: analysis.started\ndata: {"test":1}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent).toHaveBeenCalledWith({
      id: 1,
      event: "analysis.started",
      data: '{"test":1}',
    });
  });

  it("parses multiple events", async () => {
    const reader = makeReader([
      'id: 1\nevent: analysis.started\ndata: {"test":1}\n\nid: 2\nevent: analysis.done\ndata: {"test":2}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledTimes(2);
    expect(onEvent).toHaveBeenNthCalledWith(1, {
      id: 1,
      event: "analysis.started",
      data: '{"test":1}',
    });
    expect(onEvent).toHaveBeenNthCalledWith(2, {
      id: 2,
      event: "analysis.done",
      data: '{"test":2}',
    });
  });

  it("handles events split across chunks", async () => {
    const reader = makeReader([
      'id: 1\nevent: analysis.started\n',
      'data: {"test":1}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent).toHaveBeenCalledWith({
      id: 1,
      event: "analysis.started",
      data: '{"test":1}',
    });
  });

  it("flushes incomplete trailing block when stream ends", async () => {
    // Stream ends while an event is still incomplete (no closing \n\n)
    // The parser should flush the remaining buffer as a final event
    const reader = makeReader([
      'id: 1\nevent: analysis.started\ndata: {"test":1}\n\n',
      'id: 2\nevent: incomplete',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    // Both events should be emitted — the trailing block is flushed
    expect(onEvent).toHaveBeenCalledTimes(2);
    expect(onEvent).toHaveBeenNthCalledWith(2, {
      id: 2,
      event: "incomplete",
      data: null,
    });
  });

  it("respects abort signal that is already aborted", async () => {
    const controller = new AbortController();
    controller.abort();
    const reader = makeReader([
      'id: 1\nevent: analysis.started\ndata: {"test":1}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent, controller.signal);
    // Already aborted — loop exits before read() is called
    expect(onEvent).not.toHaveBeenCalled();
    expect(reader.read).not.toHaveBeenCalled();
  });

  it("parses id as integer", async () => {
    const reader = makeReader([
      'id: 42\nevent: test\ndata: {}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent.mock.calls[0][0].id).toBe(42);
  });

  it("handles missing id field", async () => {
    const reader = makeReader([
      'event: test\ndata: {"x":1}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent.mock.calls[0][0].id).toBeNull();
  });

  it("skips blocks with no event or data fields", async () => {
    // A block with only an id: line should be silently skipped
    const reader = makeReader([
      'id: 99\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).not.toHaveBeenCalled();
  });

  it("emits event when event field is set but data is absent", async () => {
    // Covers the truthy event.event || event.data branch where only event is set
    const reader = makeReader([
      'id: 5\nevent: ping\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent.mock.calls[0][0]).toEqual({ id: 5, event: "ping", data: null });
  });

  it("accumulates multiple data: lines with newline separator", async () => {
    const reader = makeReader([
      'id: 1\nevent: test\ndata: line1\ndata: line2\ndata: line3\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent.mock.calls[0][0].data).toBe("line1\nline2\nline3");
  });

  it("runs without signal (no abort signal provided)", async () => {
    // Covers the signal?.aborted path when signal is undefined
    const reader = makeReader([
      'event: test\ndata: {"ok":true}\n\n',
    ]);
    const onEvent = vi.fn();
    await parseSSEStream(reader, onEvent);
    expect(onEvent).toHaveBeenCalledOnce();
  });
});
