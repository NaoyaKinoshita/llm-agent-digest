import { useEffect, useRef } from "react";

import { AnswerView } from "../components/AnswerView";
import { QuestionForm } from "../components/QuestionForm";
import { useChat } from "../useChat";

const EXAMPLES = [
  "ボリボリおかきの懸賞に応募するハガキを作って",
  "ボリボリおかきの味をレーダーチャートで見せて",
  "ボリボリおかきの懸賞ハガキに載せるメッセージだけ書いて",
  "おかき別の月間販売袋数を棒グラフで見せて",
];

export function ChatPage() {
  const { turns, send, reset } = useChat();
  const waiting = turns.at(-1)?.status === "waiting";
  const lastQuestion = useRef<HTMLDivElement>(null);

  // 長い画面が届いても答えの先頭から読めるよう、最後ではなく質問の位置に合わせる
  useEffect(() => {
    lastQuestion.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, [turns.length]);

  return (
    <div className="mx-auto flex min-h-dvh max-w-5xl flex-col px-6">
      <header className="flex items-center justify-between gap-4 py-5">
        <div>
          <h1 className="text-xl font-bold">おかきの懸賞ハガキ係</h1>
          <p className="text-sm text-ink-sub">
            気持ちを書く係と、味をグラフにする係が、いっしょにハガキを作ります
          </p>
        </div>
        <button
          type="button"
          onClick={reset}
          disabled={turns.length === 0}
          className="h-10 shrink-0 cursor-pointer rounded-full border border-line-strong bg-white px-5 text-sm font-semibold hover:bg-canvas disabled:cursor-default disabled:opacity-60"
        >
          新しい会話
        </button>
      </header>

      <main className="flex flex-1 flex-col gap-8 pb-8">
        {turns.length === 0 && (
          <ul className="flex flex-wrap gap-2">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => send(example)}
                  className="cursor-pointer rounded-full border border-line-strong bg-white px-4 py-2 text-left text-sm hover:bg-accent-soft"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        )}
        {turns.map((turn, i) => (
          <article key={turn.id} className="flex flex-col gap-4">
            <div
              ref={i === turns.length - 1 ? lastQuestion : undefined}
              className="max-w-[80%] scroll-mt-4 self-end rounded-2xl bg-accent-soft px-4 py-3 text-[15px] whitespace-pre-wrap"
            >
              {turn.question}
            </div>
            <AnswerView turn={turn} />
          </article>
        ))}
      </main>

      <footer className="sticky bottom-0 bg-canvas pb-5">
        <QuestionForm disabled={waiting} onSend={send} />
      </footer>
    </div>
  );
}
