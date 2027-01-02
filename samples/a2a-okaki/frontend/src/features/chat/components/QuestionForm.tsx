import { useState } from "react";

// backend の MAX_TEXT_LENGTH と揃える
const MAX_TEXT_LENGTH = 4000;

type Props = { disabled: boolean; onSend: (question: string) => void };

export function QuestionForm({ disabled, onSend }: Props) {
  const [text, setText] = useState("");
  const canSend = !disabled && text.trim() !== "";

  const send = () => {
    if (!canSend) return;
    onSend(text.trim());
    setText("");
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        send();
      }}
      className="flex items-end gap-3 rounded-2xl border border-line-strong bg-white p-3"
    >
      <textarea
        aria-label="質問"
        value={text}
        maxLength={MAX_TEXT_LENGTH}
        rows={2}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
            e.preventDefault();
            send();
          }
        }}
        placeholder="質問を書く（⌘ / Ctrl + Enter で送る）"
        className="min-w-0 flex-1 resize-y px-2 py-1 text-[15px] outline-none"
      />
      <button
        type="submit"
        disabled={!canSend}
        className="h-10 shrink-0 cursor-pointer rounded-full bg-accent px-6 text-sm font-bold text-white hover:bg-accent-dark disabled:cursor-default disabled:bg-[#dfe6e1] disabled:text-[#5a6961]"
      >
        送る
      </button>
    </form>
  );
}
