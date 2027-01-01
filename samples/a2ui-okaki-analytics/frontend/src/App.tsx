import { useEffect, useRef } from "react";

import { ChatForm } from "./components/ChatForm";
import { ExampleQuestions } from "./components/ExampleQuestions";
import { MessageList } from "./components/MessageList";
import type { ChatPhase } from "./types";
import { useChat } from "./useChat";

const PHASE_LABELS: Record<ChatPhase, string> = {
  reading: "質問を読んでいます",
  fetching: "BigQuery のデータを読んでいます",
  charting: "A2UI ダッシュボードを作っています",
};

export function App() {
  const { messages, phase, error, send, abort, reset } = useChat();
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, phase]);

  return (
    <div className="mx-auto flex min-h-screen max-w-5xl flex-col gap-5 px-4 py-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="m-0 text-xl font-bold text-ink">
            BigQuery × A2UI v1.0 おかき分析
          </h1>
          <p className="m-0 mt-1 text-sm text-ink-sub">
            Google ADK（a2ui-adk）＋ FastAPI SSE ＋
            React（@a2ui/react）最小サンプル
          </p>
        </div>
        <button
          type="button"
          onClick={reset}
          className="cursor-pointer rounded-full border border-line-strong bg-white px-4 py-2 text-xs font-semibold text-ink hover:bg-canvas"
        >
          会話をリセット
        </button>
      </header>

      <main className="flex flex-1 flex-col gap-5 rounded-2xl border border-line bg-white p-6 shadow-[0_1px_2px_rgba(20,32,26,0.04)]">
        {messages.length === 0 && <ExampleQuestions onSelect={send} />}
        <MessageList messages={messages} />

        {phase && (
          <p
            role="status"
            className="m-0 flex items-center gap-2 text-sm text-ink-sub"
          >
            <span className="inline-block size-2 animate-pulse rounded-full bg-accent" />
            {PHASE_LABELS[phase]}...
          </p>
        )}
        {error && (
          <p
            role="alert"
            className="m-0 rounded-xl border border-[#f6d9c5] bg-[#fff7f0] px-4 py-3 text-sm text-alert"
          >
            {error}
          </p>
        )}
        <div ref={bottomRef} />

        <ChatForm busy={phase !== null} onSend={send} onAbort={abort} />
      </main>
    </div>
  );
}
