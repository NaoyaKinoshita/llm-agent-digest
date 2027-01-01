import { useEffect, useRef, useState } from "react";

import { streamChat } from "./sse";
import type {
  AssistantMessage,
  ChatEvent,
  ChatMessage,
  ChatPhase,
} from "./types";

/** 会話の状態を持ち、SSE で届いたイベントを最後の回答に反映する */
export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  // null 以外なら回答の生成中
  const [phase, setPhase] = useState<ChatPhase | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const updateAnswer = (
    update: (answer: AssistantMessage) => Partial<AssistantMessage>,
  ) =>
    setMessages((prev) => {
      const last = prev.at(-1);
      return last?.role === "assistant"
        ? [...prev.slice(0, -1), { ...last, ...update(last) }]
        : prev;
    });

  const applyEvent = ({ event, data }: ChatEvent) => {
    switch (event) {
      case "phase":
        setPhase(data.phase);
        break;
      case "a2ui":
        updateAnswer((answer) => ({
          a2uiMessages: [...answer.a2uiMessages, ...data.messages],
        }));
        break;
      case "dataset": {
        const { result_id, ...dataset } = data;
        updateAnswer((answer) => ({
          datasets: { ...answer.datasets, [result_id]: dataset },
        }));
        break;
      }
      case "text":
        updateAnswer(() => ({ text: data.text }));
        break;
      case "error":
        setError(data.message);
        break;
      case "done":
        setSessionId(data.session_id);
        break;
    }
  };

  const send = async (question: string) => {
    if (phase) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setMessages((prev) => [
      ...prev,
      { role: "user", text: question },
      { role: "assistant", text: "", a2uiMessages: [], datasets: {} },
    ]);
    setPhase("reading");
    setError(null);

    try {
      for await (const event of streamChat(
        question,
        sessionId,
        controller.signal,
      )) {
        applyEvent(event);
      }
    } catch (e: unknown) {
      if (!controller.signal.aborted) {
        setError(e instanceof Error ? e.message : "通信に失敗しました。");
      }
    } finally {
      // リセット直後に次の質問を送った場合、古い通信の後始末で新しい状態を消さない
      if (abortRef.current === controller) setPhase(null);
    }
  };

  const abort = () => abortRef.current?.abort();

  const reset = () => {
    abort();
    abortRef.current = null;
    setMessages([]);
    setSessionId(null);
    setPhase(null);
    setError(null);
  };

  return { messages, phase, error, send, abort, reset };
}
