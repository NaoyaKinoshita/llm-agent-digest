import { afterEach, expect, test, vi } from "vitest";

import { ApiError, sendQuestion } from "./api";
import { CONNECTION_ERROR_MESSAGE, toErrorMessage } from "./turn";
import type { ChatEvent } from "./types";

afterEach(() => vi.unstubAllGlobals());

const stubResponse = (response: Response) => {
  const fetchMock = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
};

const collect = async (contextId: string | null = null) => {
  const events: ChatEvent[] = [];
  const { signal } = new AbortController();
  for await (const e of sendQuestion("質問", contextId, signal)) events.push(e);
  return events;
};

test("ping を飛ばし、途中で切れて届いても元のイベントに戻す", async () => {
  const bytes = new TextEncoder().encode(
    'event: started\ndata: {"context_id":"c"}\n\n: ping\n\n' +
      'event: text\ndata: {"text":"おかき"}\n\nevent: done\ndata: {}\n\n',
  );
  // 日本語の途中を含め、1バイトずつに分けて流す
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const byte of bytes) controller.enqueue(new Uint8Array([byte]));
      controller.close();
    },
  });
  stubResponse(new Response(body));
  expect(await collect()).toEqual([
    { name: "started", data: { context_id: "c" } },
    { name: "text", data: { text: "おかき" } },
    { name: "done", data: {} },
  ]);
});

test("会話 ID を付けて送る", async () => {
  const fetchMock = stubResponse(new Response(""));
  await collect("c1");
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toBe("/api/v1/chat/messages");
  expect(JSON.parse(init.body)).toEqual({ text: "質問", context_id: "c1" });
});

test("API が断ったときは例外にする", async () => {
  stubResponse(new Response("{}", { status: 422 }));
  await expect(collect()).rejects.toThrow("422");
});

test("ログイン切れを見分けられる形で失敗させる", async () => {
  const fetchMock = stubResponse(new Response("", { status: 401 }));
  const error = await collect().catch((e: unknown) => e);
  expect(toErrorMessage(error)).toContain("ログインの期限");
  // この印が無いと、IAP は 401 ではなくログイン画面への移動を返す
  const headers = fetchMock.mock.calls[0][1].headers;
  expect(headers["X-Requested-With"]).toBe("XMLHttpRequest");
});

test("通信の失敗と、API が断ったことを別の文章にする", () => {
  const connection = toErrorMessage(new TypeError("Failed to fetch"));
  expect(connection).toBe(CONNECTION_ERROR_MESSAGE);
  expect(toErrorMessage(new ApiError(500))).not.toBe(connection);
});

test("返事が止まったままなら、時間で打ち切る", async () => {
  const limit = new AbortController();
  const timeout = vi.spyOn(AbortSignal, "timeout");
  timeout.mockReturnValue(limit.signal);
  const fetchMock = stubResponse(new Response(""));
  await collect();
  const { signal } = fetchMock.mock.calls[0][1];
  expect(signal.aborted).toBe(false);
  limit.abort();
  expect(signal.aborted).toBe(true);
  expect(timeout.mock.calls[0][0]).toBeGreaterThan(230_000);
  timeout.mockRestore();
});
