const EXAMPLES = [
  "おかき別の月間販売袋数を KPI カードと棒グラフ・一覧表で見せて",
  "定番ザクザクおかきの味パラメータをレーダーチャートで見せて",
  "定番ザクザクおかき、極硬醤油げんこつ、濃厚ざらめ甘醤油おかきの味をレーダーチャートで比べて",
  "食べるシーン別のレビュー割合を円グラフで見せて",
  "全おかきの味パラメータと価格を一覧表で見せて",
];

type ExampleQuestionsProps = { onSelect: (question: string) => void };

export function ExampleQuestions({ onSelect }: ExampleQuestionsProps) {
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-dashed border-line-strong bg-canvas px-5 py-6">
      <p className="m-0 text-sm font-semibold text-ink">
        質問例をクリックして試せます
      </p>
      <div className="flex flex-wrap gap-2">
        {EXAMPLES.map((example) => (
          <button
            key={example}
            type="button"
            onClick={() => onSelect(example)}
            className="cursor-pointer rounded-full border border-line-strong bg-white px-3.5 py-1.5 text-left text-xs text-ink hover:bg-accent-soft"
          >
            {example}
          </button>
        ))}
      </div>
    </div>
  );
}
