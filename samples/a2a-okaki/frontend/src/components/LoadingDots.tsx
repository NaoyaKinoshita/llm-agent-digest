/**
 * 処理が進んでいることを見せる「…」（3つの点が順に上下する）。エージェントが考えている間の文言やバッジに添える。
 * 動きを減らす設定（prefers-reduced-motion）では動かさない。読み上げでは読まない（文言のほうで伝える）。
 */
export function LoadingDots() {
  return (
    <span aria-hidden="true" className="inline-flex items-end gap-[3px] pl-0.5">
      {[0, 150, 300].map((delay) => (
        <span
          key={delay}
          className="size-1 animate-bounce rounded-full bg-current motion-reduce:animate-none"
          style={{ animationDelay: `${delay}ms` }}
        />
      ))}
    </span>
  );
}
