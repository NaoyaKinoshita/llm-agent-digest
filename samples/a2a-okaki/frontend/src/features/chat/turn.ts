import { ApiError } from "./api";
import type { Artifact, ArtifactPart, ChatEvent, Turn } from "./types";

export const CONNECTION_ERROR_MESSAGE =
  "通信が切れました。もう一度お試しください。";

/** 質問を送れなかったときに、利用者に見せる文章 */
export function toErrorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return CONNECTION_ERROR_MESSAGE;
  return error.status === 401
    ? "ログインの期限が切れました。画面を読み込み直してください（この会話は消えます）。"
    : "質問を受け付けられませんでした。時間をおいて、もう一度お試しください。";
}

export const createTurn = (question: string): Turn => ({
  id: crypto.randomUUID(),
  question,
  status: "waiting",
  artifacts: [],
  texts: [],
  errorMessage: null,
});

export const failTurn = (turn: Turn, message: string): Turn => ({
  ...turn,
  status: "failed",
  errorMessage: message,
});

/** 届いたイベントを、表示中の答えに反映する */
export function applyEvent(turn: Turn, event: ChatEvent): Turn {
  switch (event.name) {
    case "part":
      return { ...turn, artifacts: addPart(turn.artifacts, event.data) };
    case "text":
      return { ...turn, texts: [...turn.texts, event.data.text] };
    case "done":
      return { ...turn, status: "done" };
    case "error":
      return failTurn(turn, event.data.message);
    default:
      return turn;
  }
}

/** 1つの画面は複数のパートに分かれて届くので、artifact_id が同じものをまとめる */
function addPart(artifacts: Artifact[], part: ArtifactPart): Artifact[] {
  if (!artifacts.some((a) => a.id === part.artifact_id)) {
    return [
      ...artifacts,
      { id: part.artifact_id, agent: part.agent, parts: [part] },
    ];
  }
  return artifacts.map((a) =>
    a.id === part.artifact_id ? { ...a, parts: [...a.parts, part] } : a,
  );
}
