export interface ParsedSSEEvent {
  id: number | null;
  event: string | null;
  data: string | null;
}

/**
 * Parse a text/event-stream response body via ReadableStream.
 * Calls onEvent for each complete event (terminated by \n\n).
 * onEvent receives parsed event with id, event type, and JSON-parsed data.
 */
export async function parseSSEStream(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  onEvent: (event: ParsedSSEEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    if (signal?.aborted) break;

    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // Split on double newline (event separator)
    const parts = buffer.split("\n\n");
    // Last part is incomplete — keep in buffer
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      const event = parseSSEBlock(part);
      if (event.event || event.data) {
        onEvent(event);
      }
    }
  }

  // Flush any remaining buffered event that wasn't terminated by \n\n
  if (buffer.trim()) {
    const event = parseSSEBlock(buffer);
    if (event.event || event.data) {
      onEvent(event);
    }
  }
}

// ======================== Private helper methods ========================

function parseSSEBlock(block: string): ParsedSSEEvent {
  const result: ParsedSSEEvent = { id: null, event: null, data: null };
  for (const line of block.split("\n")) {
    if (line.startsWith("id:")) {
      const val = line.slice(3).trim();
      result.id = parseInt(val, 10);
    } else if (line.startsWith("event:")) {
      result.event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      const val = line.slice(5).trim();
      result.data = result.data ? result.data + "\n" + val : val;
    }
  }
  return result;
}
