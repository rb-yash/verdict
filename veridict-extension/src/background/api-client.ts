import { getBackendUrl, getInternalApiKey, getOpenAIKey } from "@/shared/utils/storage";
import { parseSSEStream, ParsedSSEEvent } from "./sse-parser";
import type { AnalysisRequest } from "@/types";

export interface SSEClientCallbacks {
  onEvent: (event: ParsedSSEEvent) => void;
  onError: (error: Error) => void;
  onDone: () => void;
}

export async function openSSEConnection(
  request: AnalysisRequest,
  callbacks: SSEClientCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const backendUrl = getBackendUrl();
  const apiKey = getInternalApiKey();
  const openaiKey = await getOpenAIKey();

  if (!openaiKey) {
    callbacks.onError(new Error("No OpenAI API key set. Open Veridict settings to add your key."));
    return;
  }

  let response: Response;

  try {
    response = await fetch(`${backendUrl}/api/v1/analyze`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": apiKey,
        "X-OpenAI-Key": openaiKey,
      },
      body: JSON.stringify(request),
      signal,
    });
  } catch (err) {
    callbacks.onError(err instanceof Error ? err : new Error(String(err)));
    return;
  }

  if (!response.ok) {
    callbacks.onError(new Error(`Backend returned ${response.status}`));
    return;
  }

  const reader = response.body?.getReader();
  if (!reader) {
    callbacks.onError(new Error("Response body is not readable"));
    return;
  }

  try {
    await parseSSEStream(reader, callbacks.onEvent, signal);
    callbacks.onDone();
  } catch (err) {
    callbacks.onError(err instanceof Error ? err : new Error(String(err)));
  }
}
