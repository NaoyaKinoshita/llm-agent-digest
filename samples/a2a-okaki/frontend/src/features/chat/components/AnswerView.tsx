import { useEffect, useState } from "react";
import { ErrorBoundary } from "react-error-boundary";

import { LoadingDots } from "@/components/LoadingDots";
import { Markdown } from "@/components/Markdown";

import { A2uiError, A2uiView } from "../a2ui/A2uiView";
import { A2UI_MEDIA_TYPE } from "../a2ui/const";
import type { Artifact, Turn } from "../types";

/** 質問1つ分の答え（画面・文章・エラー） */
export function AnswerView({ turn }: { turn: Turn }) {
  // 画面は複数のパートに分かれて届く。全部そろってから描く
  if (turn.status === "waiting") return <Waiting />;
  return (
    <div className="flex flex-col gap-4">
      {turn.artifacts.map((artifact) => (
        <ArtifactView key={artifact.id} artifact={artifact} />
      ))}
      {turn.texts.map((text, i) => (
        <Markdown key={i} markdown={text} />
      ))}
      {turn.errorMessage && (
        <p role="alert" className="text-sm font-semibold text-alert">
          {turn.errorMessage}
        </p>
      )}
    </div>
  );
}

function ArtifactView({ artifact }: { artifact: Artifact }) {
  const canShow = artifact.parts.every((p) => p.media_type === A2UI_MEDIA_TYPE);
  return (
    <section className="flex flex-col gap-2">
      {artifact.agent && (
        <p className="w-fit rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent-dark">
          {artifact.agent} が作成
        </p>
      )}
      {canShow ? (
        <ErrorBoundary fallback={<A2uiError />}>
          <A2uiView artifact={artifact} />
        </ErrorBoundary>
      ) : (
        <p className="text-sm text-alert">この形式は表示できません。</p>
      )}
    </section>
  );
}

function Waiting() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const startedAt = Date.now();
    const timer = window.setInterval(
      () => setSeconds(Math.floor((Date.now() - startedAt) / 1000)),
      1000,
    );
    return () => window.clearInterval(timer);
  }, []);
  return (
    <p className="flex items-center gap-2 text-sm text-ink-sub">
      <span role="status">
        エージェントに頼んでいます（2分ほどかかることがあります）
      </span>
      <LoadingDots />
      <span className="tabular-nums">{seconds}秒</span>
    </p>
  );
}
