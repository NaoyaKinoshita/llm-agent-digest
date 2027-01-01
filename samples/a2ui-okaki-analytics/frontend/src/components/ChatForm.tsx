import { useState } from "react";

type ChatFormProps = {
  busy: boolean;
  onSend: (question: string) => void;
  onAbort: () => void;
};

export function ChatForm({ busy, onSend, onAbort }: ChatFormProps) {
  const [input, setInput] = useState("");

  const submit = () => {
    const question = input.trim();
    if (!question || busy) return;
    onSend(question);
    setInput("");
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
      className="mt-auto flex flex-col gap-3 border-t border-line pt-4"
    >
      <textarea
        value={input}
        rows={2}
        disabled={busy}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
            e.preventDefault();
            submit();
          }
        }}
        placeholder="おかきの味や売上について質問する（Ctrl/Cmd + Enter で送信）"
        className="box-border w-full resize-y rounded-xl border border-line-strong px-3 py-2.5 text-[15px] text-ink disabled:bg-canvas"
      />
      <div className="flex items-center justify-between gap-3">
        <span className="text-xs text-ink-sub">
          部品: Callout / KPI / レーダー / 棒 / 円 / 表
        </span>
        <div className="flex items-center gap-2">
          {busy && (
            <button
              type="button"
              onClick={onAbort}
              className="cursor-pointer rounded-full border border-line-strong bg-white px-4 py-2 text-sm font-semibold text-ink hover:bg-canvas"
            >
              中断
            </button>
          )}
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="cursor-pointer rounded-full bg-accent px-5 py-2 text-sm font-semibold text-white hover:bg-accent-dark disabled:cursor-default disabled:opacity-50"
          >
            送信
          </button>
        </div>
      </div>
    </form>
  );
}
