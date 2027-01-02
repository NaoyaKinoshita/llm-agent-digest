import { EventSourceParserStream } from "eventsource-parser/stream";

import { apiPath } from "@/config/paths";

import type { ChatEvent } from "./types";

// backend が答えを待つ上限（230秒）より長くする。回線が無言で切れたときに、待ち続けないため
const TIMEOUT_MS = 250_000;

/** API が答えを始める前に断った */
export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`API error: ${status}`);
  }
}

/**
 * 質問を送り、答えのイベントを届いた順に返す。
 * ブラウザ標準の EventSource は GET しか送れないので、fetch で受け取って読む。
 */
export async function* sendQuestion(
  text: string,
  contextId: string | null,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await fetch(apiPath("/chat/messages"), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      // ログインが切れたとき、IAP はふつうログイン画面へ移そうとする（fetch では通信の失敗に
      // 見える）。この印があると、代わりに 401 を返す
      "X-Requested-With": "XMLHttpRequest",
    },
    body: JSON.stringify({ text, context_id: contextId }),
    signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
  });
  if (!response.ok || !response.body) throw new ApiError(response.status);

  const reader = response.body
    .pipeThrough(new TextDecoderStream())
    .pipeThrough(new EventSourceParserStream())
    .getReader();
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    yield { name: value.event, data: JSON.parse(value.data) } as ChatEvent;
  }
}
