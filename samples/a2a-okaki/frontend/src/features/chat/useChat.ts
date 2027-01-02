import { useCallback, useEffect, useRef, useState } from "react";

import { sendQuestion } from "./api";
import {
  applyEvent,
  CONNECTION_ERROR_MESSAGE,
  createTurn,
  failTurn,
  toErrorMessage,
} from "./turn";
import type { Turn } from "./types";

/** 1つの会話。画面を読み込み直すと消える（会話は保存していない） */
export function useChat() {
  const [turns, setTurns] = useState<Turn[]>([]);
  // 2回目以降の質問で送ると、orchestrator が同じ会話の続きとして扱う
  const contextId = useRef<string | null>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);

  const send = useCallback(async (question: string) => {
    const controller = new AbortController();
    request.current = controller;
    const turn = createTurn(question);
    const update = (change: (current: Turn) => Turn) =>
      setTurns((all) => all.map((t) => (t.id === turn.id ? change(t) : t)));

    // done も error も届かないまま終わったら、途中で切れている
    let failureMessage = CONNECTION_ERROR_MESSAGE;
    setTurns((all) => [...all, turn]);
    try {
      for await (const event of sendQuestion(
        question,
        contextId.current,
        controller.signal,
      )) {
        if (event.name === "started") contextId.current = event.data.context_id;
        update((current) => applyEvent(current, event));
      }
    } catch (error) {
      // 「新しい会話」を押したときなど、こちらから止めた場合は何も出さない
      if (controller.signal.aborted) return;
      console.error("chat request failed", error);
      failureMessage = toErrorMessage(error);
    }
    update((current) =>
      current.status === "waiting"
        ? failTurn(current, failureMessage)
        : current,
    );
  }, []);

  const reset = useCallback(() => {
    request.current?.abort();
    contextId.current = null;
    setTurns([]);
  }, []);

  return { turns, send, reset };
}
