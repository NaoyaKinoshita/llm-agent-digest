// SSE のイベントは backend の apps/v1/chat/schema.py と揃える

export type ArtifactPart = {
  artifact_id: string;
  artifact_name: string;
  /** 作ったエージェントの名前 */
  agent: string;
  media_type: string;
  data: unknown;
};

export type ChatEvent =
  | { name: "started"; data: { context_id: string } }
  | { name: "part"; data: ArtifactPart }
  | { name: "text"; data: { text: string } }
  | { name: "done"; data: Record<string, never> }
  | { name: "error"; data: { message: string } };

/** 文章以外の成果物1つ（A2UI の画面など） */
export type Artifact = {
  id: string;
  agent: string;
  parts: ArtifactPart[];
};

/** 質問1つと、その答え */
export type Turn = {
  id: string;
  question: string;
  status: "waiting" | "done" | "failed";
  artifacts: Artifact[];
  texts: string[];
  errorMessage: string | null;
};

export type ChartType = "bar" | "pie" | "radar" | "table";

export type Row = Record<string, unknown>;

/** A2UI のデータモデル /datasets/<result_id> に入る値。エージェントが画面と一緒に送る */
export type Dataset = {
  columns: string[];
  rows: Row[];
  truncated: boolean;
};
