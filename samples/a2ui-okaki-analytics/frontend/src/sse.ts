import type { ChatEvent } from "./types";

/** POST /api/chat を呼び、SSE のイベントを届いた順に返す */
export async function* streamChat(
  question: string,
  sessionId: string | null,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, session_id: sessionId }),
    signal,
  });
  if (!response.ok || !response.body) {
    throw new Error(`サーバーエラー (${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += decoder.decode(value, { stream: true });

    // 1イベントは「event: 名前\ndata: JSON\n\n」。途中で切れた末尾は次の受信に回す
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const [eventLine, dataLine] = frame.split("\n");
      yield {
        event: eventLine.slice("event: ".length),
        data: JSON.parse(dataLine.slice("data: ".length)),
      } as ChatEvent;
    }
  }
}
